from fastapi import APIRouter

from ..db import connect, get_conn, rows_to_dicts


router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
def list_history(limit: int = 30) -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute(
            """
            SELECT id, mode, task_id, domain, prompt, user_answer, score, result_json, created_at
            FROM attempts
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    finally:
        conn.close()
    return rows_to_dicts(rows)


@router.delete("")
def clear_history() -> dict:
    with get_conn() as conn:
        attempts = conn.execute("SELECT COUNT(*) AS count FROM attempts").fetchone()["count"]
        interviews = conn.execute("SELECT COUNT(*) AS count FROM interviews").fetchone()["count"]
        generations = conn.execute("SELECT COUNT(*) AS count FROM generations").fetchone()["count"]
        conn.execute("DELETE FROM attempts")
        conn.execute("DELETE FROM interviews")
        conn.execute("DELETE FROM generations")
    return {
        "cleared": True,
        "attempts": attempts,
        "interviews": interviews,
        "generations": generations,
    }

