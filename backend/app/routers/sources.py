from fastapi import APIRouter

from ..db import connect, rows_to_dicts


router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.get("")
def list_sources() -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id, file_name, kind, page_count, created_at FROM sources ORDER BY kind, file_name"
        ).fetchall()
    finally:
        conn.close()
    return rows_to_dicts(rows)


