from fastapi import APIRouter, HTTPException

from ..schemas import TestGenerateRequest
from ..services.task_generator import generate_tests


router = APIRouter(prefix="/api/tests", tags=["tests"])


@router.post("/generate")
def generate(request: TestGenerateRequest) -> dict:
    try:
        return generate_tests(request.domain, request.difficulty, request.count)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
