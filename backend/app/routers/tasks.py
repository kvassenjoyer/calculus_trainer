from fastapi import APIRouter, HTTPException, Query

from ..db import connect, row_to_dict, rows_to_dicts
from ..schemas import GenerateTaskRequest
from ..services.task_generator import generate_task


router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("")
def list_tasks(mode: str = Query(...), domain: str | None = None) -> list[dict]:
    params: list = [mode]
    sql = """
        SELECT tasks.id, mode, domain, title, prompt, source_file, source_page, is_generated, metadata_json, tasks.created_at,
               (SELECT id FROM sources WHERE sources.file_name = tasks.source_file LIMIT 1) AS source_id
        FROM tasks
        WHERE mode = ?
    """
    if domain:
        sql += " AND domain = ?"
        params.append(domain)
    sql += " ORDER BY is_generated, id"
    conn = connect()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    return rows_to_dicts(rows)


@router.get("/{task_id}")
def get_task(task_id: int) -> dict:
    conn = connect()
    try:
        row = conn.execute(
            """
            SELECT tasks.*,
                   (SELECT id FROM sources WHERE sources.file_name = tasks.source_file LIMIT 1) AS source_id
            FROM tasks
            WHERE tasks.id = ?
            """,
            (task_id,),
        ).fetchone()
    finally:
        conn.close()
    task = row_to_dict(row)
    if not task:
        raise HTTPException(status_code=404, detail="Задание не найдено")
    return task


@router.post("/generate")
def generate(request: GenerateTaskRequest) -> dict:
    base_prompt = request.base_prompt
    if request.base_task_id and not base_prompt:
        conn = connect()
        try:
            row = conn.execute("SELECT prompt FROM tasks WHERE id = ?", (request.base_task_id,)).fetchone()
        finally:
            conn.close()
        if row:
            base_prompt = row["prompt"]
    try:
        return generate_task(request.mode, request.domain, base_prompt)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
