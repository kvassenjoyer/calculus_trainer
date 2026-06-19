from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


Mode = Literal["theory"]


class SourceRef(BaseModel):
    file: str
    page: int | None = None
    quote: str | None = None


class EvaluationResult(BaseModel):
    score: int = Field(ge=0, le=100)
    strengths: list[str] = []
    weaknesses: list[str] = []
    reference_answer: str
    source_refs: list[SourceRef] = []
    raw_response: str | None = None
    unstructured: bool = False


class EvaluateRequest(BaseModel):
    mode: Mode
    task_id: int | None = None
    domain: str
    prompt: str
    user_answer: str


class GenerateTaskRequest(BaseModel):
    mode: Mode
    domain: str
    base_task_id: int | None = None
    base_prompt: str | None = None


class TestGenerateRequest(BaseModel):
    domain: str = "Случайная тема"
    difficulty: Literal["легко", "средне", "сложно"] = "средне"
    count: Literal[5, 10, 20] = 5


class TestQuestion(BaseModel):
    domain: str
    question: str
    options: list[dict[str, str]]
    correct_option_id: str
    explanation: str
    source_refs: list[SourceRef] = []


class TestGenerateResponse(BaseModel):
    questions: list[TestQuestion]


class InterviewStartRequest(BaseModel):
    domain: str = "Случайная тема"


class InterviewAnswerRequest(BaseModel):
    interview_id: int
    user_answer: str


class InterviewStep(BaseModel):
    score: int = Field(ge=0, le=100)
    strengths: list[str] = []
    weaknesses: list[str] = []
    reference_answer: str
    next_strategy: str
    next_question: str
    source_refs: list[SourceRef] = []


class InterviewReport(BaseModel):
    questions_count: int
    average_score: float
    strong_topics: list[str] = []
    weak_topics: list[str] = []
    mistakes: list[str] = []
    recommendations: list[str] = []
    source_refs: list[SourceRef] = []


JsonDict = dict[str, Any]
