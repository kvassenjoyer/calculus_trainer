from __future__ import annotations

from datetime import datetime
from hashlib import sha1
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
from typing import Callable

from ..config import EXTRACTED_DIR, OCR_CACHE_DIR, RAW_DIR, get_settings
from ..db import get_conn, init_db, insert_chunk, insert_task, reset_index, upsert_source
from .task_parser import FALLBACK_QUESTIONS, parse_exam_tasks


def _require_fitz():
    try:
        import fitz  # type: ignore
    except ModuleNotFoundError as exc:
        raise RuntimeError("Не установлен PyMuPDF. Выполните: pip install -r backend/requirements.txt") from exc
    return fitz


EXAM_FILE_NAME = "Вопросы_4_семестр.pdf"
ProgressCallback = Callable[[int, str], None]

_PROGRESS_LOCK = threading.Lock()
_REBUILD_LOCK = threading.Lock()
_PROGRESS: dict = {
    "running": False,
    "phase": "idle",
    "message": "Индексация еще не запускалась.",
    "percent": 0,
    "current_file": None,
    "current_page": 0,
    "total_pages": 0,
    "processed_pages": 0,
    "sources_total": 0,
    "sources_done": 0,
    "chunks": 0,
    "tasks": 0,
    "error": None,
    "started_at": None,
    "finished_at": None,
}


def _set_progress(**updates) -> None:
    with _PROGRESS_LOCK:
        _PROGRESS.update(updates)
        total_pages = int(_PROGRESS.get("total_pages") or 0)
        processed_pages = int(_PROGRESS.get("processed_pages") or 0)
        if total_pages > 0:
            _PROGRESS["percent"] = min(100, round(processed_pages * 100 / total_pages))


def progress_snapshot() -> dict:
    with _PROGRESS_LOCK:
        return dict(_PROGRESS)


def _clean_text(text: str) -> str:
    return " ".join(text.split())


def _ocr_available() -> bool:
    return shutil.which("tesseract") is not None


def _cache_key(path: Path, page_number: int) -> str:
    stat = path.stat()
    raw = f"{path.resolve()}:{stat.st_size}:{int(stat.st_mtime)}:{page_number}"
    return sha1(raw.encode("utf-8", errors="ignore")).hexdigest()


def _ocr_cache_path(path: Path, page_number: int) -> Path:
    return OCR_CACHE_DIR / f"{_cache_key(path, page_number)}.txt"


def _ocr_page(path: Path, page, page_number: int) -> str:
    settings = get_settings()
    cache_path = _ocr_cache_path(path, page_number)
    if cache_path.exists():
        return cache_path.read_text(encoding="utf-8", errors="ignore")
    if not _ocr_available():
        return ""

    zoom = settings.ocr_dpi / 72
    matrix = _require_fitz().Matrix(zoom, zoom)
    with tempfile.TemporaryDirectory() as tmp:
        image_path = Path(tmp) / "page.png"
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        pix.save(image_path)
        try:
            completed = subprocess.run(
                ["tesseract", str(image_path), "stdout", "-l", settings.ocr_lang, "--psm", "6"],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=settings.ocr_timeout,
            )
        except (subprocess.SubprocessError, OSError):
            return ""

    text = completed.stdout if completed.returncode == 0 else ""
    cache_path.write_text(text, encoding="utf-8")
    return text


def pdf_pages(path: Path, on_page: ProgressCallback | None = None) -> list[tuple[int, str]]:
    fitz = _require_fitz()
    settings = get_settings()
    pages: list[tuple[int, str]] = []
    with fitz.open(path) as doc:
        for index, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            phase = "text"
            if settings.ocr_enabled and len(_clean_text(text)) < settings.ocr_min_text_length:
                phase = "ocr"
                ocr_text = _ocr_page(path, page, index)
                if len(_clean_text(ocr_text)) > len(_clean_text(text)):
                    text = ocr_text
            pages.append((index, text))
            if on_page:
                on_page(index, phase)
    return pages


def pdf_page_count(path: Path) -> int:
    fitz = _require_fitz()
    with fitz.open(path) as doc:
        return int(doc.page_count)


def _chunks_from_pages(pages: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    settings = get_settings()
    chunks: list[tuple[int, int, str]] = []
    buffer = ""
    start_page = pages[0][0] if pages else 1
    end_page = start_page

    for page_num, text in pages:
        clean = " ".join(text.split())
        if not clean:
            continue
        if not buffer:
            start_page = page_num
        if len(buffer) + len(clean) + 1 <= settings.chunk_size:
            buffer = f"{buffer}\n{clean}".strip()
            end_page = page_num
            continue
        if buffer:
            chunks.append((start_page, end_page, buffer))
            overlap = buffer[-settings.chunk_overlap :] if settings.chunk_overlap > 0 else ""
            buffer = f"{overlap}\n{clean}".strip()
            start_page = page_num
            end_page = page_num
    if buffer:
        chunks.append((start_page, end_page, buffer))
    return chunks


def _source_kind(path: Path) -> str:
    if path.name.casefold() == EXAM_FILE_NAME.casefold():
        return "exam"
    return "lecture"


def _collect_pdfs() -> list[Path]:
    pdfs = sorted(RAW_DIR.rglob("*.pdf"), key=lambda path: (0 if _source_kind(path) == "exam" else 1, path.name.casefold()))
    return [path for path in pdfs if path.is_file()]


def _find_raw_pdf(file_name: str) -> Path:
    requested = file_name.casefold()
    for path in _collect_pdfs():
        if path.name.casefold() == requested:
            return path
    raise FileNotFoundError(f"Файл {file_name} не найден в data/raw.")


def index_files() -> list[dict]:
    init_db()
    pdfs = _collect_pdfs()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.file_name, s.kind, s.page_count, COUNT(c.id) AS chunks
            FROM sources s
            LEFT JOIN chunks c ON c.source_id = s.id
            GROUP BY s.id
            """
        ).fetchall()
    indexed = {row["file_name"]: dict(row) for row in rows}
    result = []
    for path in pdfs:
        info = indexed.get(path.name, {})
        result.append(
            {
                "file_name": path.name,
                "kind": _source_kind(path),
                "size": path.stat().st_size,
                "indexed": path.name in indexed,
                "page_count": info.get("page_count"),
                "chunks": info.get("chunks", 0),
            }
        )
    return result


def _has_text(pages: list[tuple[int, str]]) -> bool:
    return any(_clean_text(text) for _, text in pages)


def _exam_fallback_pages() -> list[tuple[int, str]]:
    text = "\n".join(f"{index}. {prompt}" for index, (_, prompt) in enumerate(FALLBACK_QUESTIONS, start=1))
    return [(1, text)]


def _replace_pdf_in_index(conn, pdf: Path, pages: list[tuple[int, str]], page_count: int) -> tuple[int, int, int]:
    kind = _source_kind(pdf)
    existing = conn.execute("SELECT id FROM sources WHERE path = ?", (str(pdf),)).fetchone()
    if existing:
        source_id = int(existing["id"])
        chunk_ids = [int(row["id"]) for row in conn.execute("SELECT id FROM chunks WHERE source_id = ?", (source_id,)).fetchall()]
        if chunk_ids:
            placeholders = ",".join("?" for _ in chunk_ids)
            conn.execute(f"DELETE FROM chunks_fts WHERE rowid IN ({placeholders})", chunk_ids)
        conn.execute("DELETE FROM chunks WHERE source_id = ?", (source_id,))

    if kind == "exam":
        conn.execute("DELETE FROM tasks WHERE is_generated = 0 AND source_file = ?", (pdf.name,))

    source_id = upsert_source(conn, file_name=pdf.name, path=str(pdf), kind=kind, page_count=page_count)
    indexed_chunks = 0
    indexed_tasks = 0
    for page_start, page_end, chunk in _chunks_from_pages(pages):
        insert_chunk(conn, source_id, pdf.name, page_start, page_end, chunk)
        indexed_chunks += 1
    if kind == "exam":
        for task in parse_exam_tasks(pages):
            insert_task(
                conn,
                mode=task.mode,
                domain=task.domain,
                title=task.title,
                prompt=task.prompt,
                source_file=pdf.name,
                source_page=task.source_page,
                metadata=task.metadata,
            )
            indexed_tasks += 1
    return 1, indexed_chunks, indexed_tasks


def rebuild_index() -> dict:
    if not _REBUILD_LOCK.acquire(blocking=False):
        raise RuntimeError("Индексация уже идет. Дождитесь завершения текущего процесса.")

    init_db()
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    indexed_sources = 0
    indexed_chunks = 0
    indexed_tasks = 0
    processed_pages = 0

    try:
        pdfs = _collect_pdfs()
        page_counts = {pdf: pdf_page_count(pdf) for pdf in pdfs}
        total_pages = sum(page_counts.values())
        _set_progress(
            running=True,
            phase="starting",
            message="Подготовка к индексации.",
            percent=0,
            current_file=None,
            current_page=0,
            total_pages=total_pages,
            processed_pages=0,
            sources_total=len(pdfs),
            sources_done=0,
            chunks=0,
            tasks=0,
            error=None,
            started_at=datetime.utcnow().isoformat(),
            finished_at=None,
        )

        with get_conn() as conn:
            reset_index(conn)

        for pdf in pdfs:
            page_count = page_counts[pdf]

            def on_page(page_number: int, phase: str) -> None:
                nonlocal processed_pages
                processed_pages += 1
                action = "OCR" if phase == "ocr" else "Чтение текста"
                _set_progress(
                    phase=phase,
                    message=f"{action}: {pdf.name}, стр. {page_number}/{page_count}.",
                    current_file=pdf.name,
                    current_page=page_number,
                    processed_pages=processed_pages,
                )

            _set_progress(
                phase="reading",
                message=f"Чтение файла {pdf.name}.",
                current_file=pdf.name,
                current_page=0,
            )
            pages = pdf_pages(pdf, on_page=on_page)
            if _source_kind(pdf) == "exam" and not _has_text(pages):
                pages = _exam_fallback_pages()
            with get_conn() as conn:
                sources_added, chunks_added, tasks_added = _replace_pdf_in_index(conn, pdf, pages, page_count)
            indexed_sources += sources_added
            indexed_chunks += chunks_added
            indexed_tasks += tasks_added
            _set_progress(
                phase="writing",
                message=f"Файл {pdf.name} добавлен в индекс.",
                sources_done=indexed_sources,
                chunks=indexed_chunks,
                tasks=indexed_tasks,
            )

        _set_progress(
            running=False,
            phase="done",
            message="Индексация завершена.",
            percent=100,
            current_file=None,
            current_page=0,
            sources_done=indexed_sources,
            chunks=indexed_chunks,
            tasks=indexed_tasks,
            finished_at=datetime.utcnow().isoformat(),
        )
        return {
            "indexed": True,
            "sources": indexed_sources,
            "chunks": indexed_chunks,
            "tasks": indexed_tasks,
            "progress": progress_snapshot(),
        }
    except Exception as exc:
        _set_progress(
            running=False,
            phase="error",
            message="Индексация завершилась с ошибкой.",
            error=str(exc),
            finished_at=datetime.utcnow().isoformat(),
        )
        raise
    finally:
        _REBUILD_LOCK.release()


def rebuild_file_index(file_name: str) -> dict:
    if not _REBUILD_LOCK.acquire(blocking=False):
        raise RuntimeError("Индексация уже идет. Дождитесь завершения текущего процесса.")

    init_db()
    pdf = _find_raw_pdf(file_name)
    page_count = pdf_page_count(pdf)
    processed_pages = 0

    try:
        _set_progress(
            running=True,
            phase="starting",
            message=f"Подготовка к индексации файла {pdf.name}.",
            percent=0,
            current_file=pdf.name,
            current_page=0,
            total_pages=page_count,
            processed_pages=0,
            sources_total=1,
            sources_done=0,
            chunks=0,
            tasks=0,
            error=None,
            started_at=datetime.utcnow().isoformat(),
            finished_at=None,
        )

        def on_page(page_number: int, phase: str) -> None:
            nonlocal processed_pages
            processed_pages += 1
            action = "OCR" if phase == "ocr" else "Чтение текста"
            _set_progress(
                phase=phase,
                message=f"{action}: {pdf.name}, стр. {page_number}/{page_count}.",
                current_file=pdf.name,
                current_page=page_number,
                processed_pages=processed_pages,
            )

        pages = pdf_pages(pdf, on_page=on_page)
        if _source_kind(pdf) == "exam" and not _has_text(pages):
            pages = _exam_fallback_pages()

        with get_conn() as conn:
            indexed_sources, indexed_chunks, indexed_tasks = _replace_pdf_in_index(conn, pdf, pages, page_count)

        _set_progress(
            running=False,
            phase="done",
            message=f"Файл {pdf.name} переиндексирован.",
            percent=100,
            current_file=None,
            current_page=0,
            sources_done=indexed_sources,
            chunks=indexed_chunks,
            tasks=indexed_tasks,
            finished_at=datetime.utcnow().isoformat(),
        )
        current = status()
        return {
            **current,
            "reindexed_file": pdf.name,
            "file_chunks": indexed_chunks,
            "file_tasks": indexed_tasks,
        }
    except Exception as exc:
        _set_progress(
            running=False,
            phase="error",
            message=f"Индексация файла {pdf.name} завершилась с ошибкой.",
            error=str(exc),
            finished_at=datetime.utcnow().isoformat(),
        )
        raise
    finally:
        _REBUILD_LOCK.release()


def status() -> dict:
    init_db()
    with get_conn() as conn:
        sources = conn.execute("SELECT COUNT(*) AS count FROM sources").fetchone()["count"]
        chunks = conn.execute("SELECT COUNT(*) AS count FROM chunks").fetchone()["count"]
        tasks = conn.execute("SELECT COUNT(*) AS count FROM tasks WHERE is_generated = 0").fetchone()["count"]
    return {
        "indexed": sources > 0 and chunks > 0 and tasks > 0,
        "sources": sources,
        "chunks": chunks,
        "tasks": tasks,
        "progress": progress_snapshot(),
    }
