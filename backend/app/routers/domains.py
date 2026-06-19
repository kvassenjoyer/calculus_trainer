from fastapi import APIRouter

from ..db import connect


router = APIRouter(prefix="/api/domains", tags=["domains"])


@router.get("")
def list_domains() -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT
                domain,
                COUNT(*) AS tasks,
                MIN(CASE WHEN is_generated = 0 THEN id END) AS first_fixed_id,
                MIN(id) AS first_id
            FROM tasks
            GROUP BY domain
            ORDER BY COALESCE(first_fixed_id, first_id), domain
            """
        ).fetchall()
    finally:
        conn.close()
    result = [{"domain": row["domain"], "tasks": row["tasks"]} for row in rows]
    if not result:
        return [
            {"domain": "Вопросы 1-7", "tasks": 0},
            {"domain": "Вопросы 8-14", "tasks": 0},
        ]
    return result

