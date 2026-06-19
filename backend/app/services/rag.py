from __future__ import annotations

from dataclasses import dataclass
import random
import re
import sqlite3

from ..config import get_settings
from ..db import connect
from .task_parser import FALLBACK_QUESTIONS


@dataclass
class ContextChunk:
    file_name: str
    page_start: int
    page_end: int
    text: str

    def ref(self) -> dict:
        return {"file": self.file_name, "page": self.page_start, "quote": self.text[:220]}


def _fts_query(query: str) -> str:
    tokens = re.findall(r"[A-Za-zА-Яа-яЁё0-9]{3,}", query)
    return " OR ".join(f'"{token}"' for token in tokens[:12]) or f'"{query[:80]}"'


def _query_tokens(query: str) -> list[str]:
    return re.findall(r"[A-Za-zА-Яа-яЁё0-9]{4,}", query)


def search_context(query: str, limit: int | None = None) -> list[ContextChunk]:
    settings = get_settings()
    limit = limit or settings.rag_top_k
    conn = connect()
    try:
        fts = _fts_query(query)
        try:
            rows = conn.execute(
                """
                SELECT c.file_name, c.page_start, c.page_end, c.text, bm25(chunks_fts) AS rank
                FROM chunks_fts
                JOIN chunks c ON c.id = chunks_fts.rowid
                WHERE chunks_fts MATCH ?
                ORDER BY rank
                LIMIT ?
                """,
                (fts, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []
        if not rows:
            like = f"%{query[:80]}%"
            rows = conn.execute(
                """
                SELECT file_name, page_start, page_end, text
                FROM chunks
                WHERE text LIKE ?
                LIMIT ?
                """,
                (like, limit),
            ).fetchall()
        if not rows:
            tokens = _query_tokens(query)
            for token in tokens[:12]:
                rows = conn.execute(
                    """
                    SELECT file_name, page_start, page_end, text
                    FROM chunks
                    WHERE text LIKE ?
                    LIMIT ?
                    """,
                    (f"%{token}%", limit),
                ).fetchall()
                if rows:
                    break
    finally:
        conn.close()
    return [
        ContextChunk(
            file_name=row["file_name"],
            page_start=int(row["page_start"]),
            page_end=int(row["page_end"]),
            text=row["text"],
        )
        for row in rows
    ]


def _domain_task_prompts(domain: str) -> list[str]:
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT prompt
            FROM tasks
            WHERE domain = ? AND mode = 'theory' AND is_generated = 0
            ORDER BY id
            """,
            (domain,),
        ).fetchall()
    finally:
        conn.close()
    return [row["prompt"] for row in rows]


def _fallback_prompts(domain: str) -> list[str]:
    return [prompt for item_domain, prompt in FALLBACK_QUESTIONS if item_domain == domain]


def _search_first_match(prompts: list[str], limit: int | None = None) -> tuple[list[ContextChunk], str]:
    shuffled = prompts[:]
    random.shuffle(shuffled)
    for prompt in shuffled:
        chunks = search_context(prompt, limit=limit)
        if chunks:
            return chunks, prompt
    if prompts:
        combined_query = " ".join(prompts)
        chunks = search_context(combined_query, limit=limit)
        if chunks:
            return chunks, combined_query
    return [], ""


def domain_queries(domain: str, fallback_query: str) -> list[str]:
    if domain == "Случайная тема":
        prompts = []
        for item_domain, _ in FALLBACK_QUESTIONS:
            prompts.extend(_domain_task_prompts(item_domain))
        if not prompts:
            prompts = [prompt for _, prompt in FALLBACK_QUESTIONS]
        return prompts or [fallback_query]

    prompts = _domain_task_prompts(domain)
    if prompts:
        return prompts
    fallback_prompts = _fallback_prompts(domain)
    return fallback_prompts or [f"{domain} {fallback_query}".strip()]


def search_context_for_domain(domain: str, fallback_query: str, limit: int | None = None) -> tuple[list[ContextChunk], str]:
    prompts = _domain_task_prompts(domain) if domain != "Случайная тема" else []
    if prompts:
        chunks, query = _search_first_match(prompts, limit=limit)
        if chunks:
            return chunks, query

    fallback_prompts = _fallback_prompts(domain) if domain != "Случайная тема" else []
    if fallback_prompts:
        chunks, query = _search_first_match(fallback_prompts, limit=limit)
        if chunks:
            return chunks, query

    query = fallback_query if domain == "Случайная тема" else f"{domain} {fallback_query}".strip()
    return search_context(query, limit=limit), query


def format_context(chunks: list[ContextChunk]) -> str:
    if not chunks:
        return ""
    parts = []
    for index, chunk in enumerate(chunks, start=1):
        page = str(chunk.page_start) if chunk.page_start == chunk.page_end else f"{chunk.page_start}-{chunk.page_end}"
        parts.append(f"[{index}] {chunk.file_name}, стр. {page}\n{chunk.text}")
    return "\n\n".join(parts)

