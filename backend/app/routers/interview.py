from fastapi import APIRouter, HTTPException

from ..schemas import InterviewAnswerRequest, InterviewStartRequest
from ..services.interview import answer_interview, finish_interview, start_interview


router = APIRouter(prefix="/api/interview", tags=["interview"])


@router.post("/start")
def start(request: InterviewStartRequest) -> dict:
    try:
        return start_interview(request.domain)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/answer")
def answer(request: InterviewAnswerRequest) -> dict:
    try:
        return answer_interview(request.interview_id, request.user_answer)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{interview_id}/finish")
def finish(interview_id: int) -> dict:
    try:
        return finish_interview(interview_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

