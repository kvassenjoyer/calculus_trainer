from fastapi import APIRouter, HTTPException

from ..schemas import EvaluateRequest
from ..services.answer_evaluator import evaluate_answer


router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/evaluate")
def evaluate(request: EvaluateRequest) -> dict:
    try:
        return evaluate_answer(
            mode=request.mode,
            domain=request.domain,
            prompt=request.prompt,
            user_answer=request.user_answer,
            task_id=request.task_id,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

