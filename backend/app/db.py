from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import json
import sqlite3
from typing import Any, Iterator

from .config import DB_PATH


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    except sqlite3.OperationalError:
        pass
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_name TEXT NOT NULL,
                path TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL,
                page_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
                file_name TEXT NOT NULL,
                page_start INTEGER NOT NULL,
                page_end INTEGER NOT NULL,
                text TEXT NOT NULL
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
            USING fts5(text, file_name, content='chunks', content_rowid='id');

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mode TEXT NOT NULL,
                domain TEXT NOT NULL,
                title TEXT NOT NULL,
                prompt TEXT NOT NULL,
                source_file TEXT,
                source_page INTEGER,
                is_generated INTEGER NOT NULL DEFAULT 0,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mode TEXT NOT NULL,
                task_id INTEGER,
                domain TEXT,
                prompt TEXT NOT NULL,
                user_answer TEXT NOT NULL,
                score INTEGER,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS generations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                domain TEXT,
                prompt TEXT,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT NOT NULL,
                status TEXT NOT NULL,
                history_json TEXT NOT NULL,
                report_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


def reset_index(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM chunks_fts")
    conn.execute("DELETE FROM chunks")
    conn.execute("DELETE FROM sources")
    conn.execute("DELETE FROM tasks WHERE is_generated = 0")


def upsert_source(conn: sqlite3.Connection, file_name: str, path: str, kind: str, page_count: int) -> int:
    now = datetime.utcnow().isoformat()
    conn.execute(
        """
        INSERT INTO sources(file_name, path, kind, page_count, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(path) DO UPDATE SET
          file_name=excluded.file_name,
          kind=excluded.kind,
          page_count=excluded.page_count
        """,
        (file_name, path, kind, page_count, now),
    )
    return int(conn.execute("SELECT id FROM sources WHERE path = ?", (path,)).fetchone()["id"])


def insert_chunk(
    conn: sqlite3.Connection,
    source_id: int,
    file_name: str,
    page_start: int,
    page_end: int,
    text: str,
) -> None:
    cur = conn.execute(
        """
        INSERT INTO chunks(source_id, file_name, page_start, page_end, text)
        VALUES (?, ?, ?, ?, ?)
        """,
        (source_id, file_name, page_start, page_end, text),
    )
    rowid = cur.lastrowid
    conn.execute(
        "INSERT INTO chunks_fts(rowid, text, file_name) VALUES (?, ?, ?)",
        (rowid, text, file_name),
    )


def insert_task(
    conn: sqlite3.Connection,
    mode: str,
    domain: str,
    title: str,
    prompt: str,
    source_file: str | None,
    source_page: int | None,
    is_generated: bool = False,
    metadata: dict[str, Any] | None = None,
) -> int:
    now = datetime.utcnow().isoformat()
    cur = conn.execute(
        """
        INSERT INTO tasks(mode, domain, title, prompt, source_file, source_page, is_generated, metadata_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            mode,
            domain,
            title,
            prompt,
            source_file,
            source_page,
            1 if is_generated else 0,
            json.dumps(metadata or {}, ensure_ascii=False),
            now,
        ),
    )
    return int(cur.lastrowid)


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    item = dict(row)
    for key in ("metadata_json", "result_json", "history_json", "report_json"):
        if key in item and item[key]:
            target = key.replace("_json", "")
            item[target] = json.loads(item[key])
            del item[key]
    return item


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [row_to_dict(row) or {} for row in rows]

