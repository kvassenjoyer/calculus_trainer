from __future__ import annotations

from datetime import datetime
import json

from ..db import get_conn, row_to_dict
from ..schemas import InterviewReport, InterviewStep
from .rag import format_context, search_context, search_context_for_domain
from .yandex_ai import chat_json


def _assistant_question(item: dict) -> str:
    return item.get("next_question") or item.get("question") or ""


def start_interview(domain: str) -> dict:
    chunks, source_query = search_context_for_domain(domain, "математический анализ экзамен")
    if not chunks:
        raise ValueError("Не удалось найти релевантный фрагмент в материалах. Попробуйте выбрать другую тему или перестроить индекс.")
    prompt = f"""
Ты начинаешь учебное собеседование по математическому анализу.

Домен: {domain}
Ориентир для поиска контекста: {source_query}
Контекст из материалов:
{format_context(chunks)}

Сформулируй первый вопрос. Он должен проверять понимание материала и не выходить за контекст.

Верни строго JSON без Markdown:
{{
  "question": "первый вопрос",
  "domain": "уточненный домен",
  "source_refs": [
    {{"file": "имя файла", "page": номер страницы, "quote": "короткий фрагмент"}}
  ]
}}
""".strip()
    data, raw, unstructured = chat_json(prompt)
    if unstructured:
        raise ValueError("AI-ассистент вернул ответ в неожиданном формате. Ниже показан исходный ответ.\n" + raw)
    history = [
        {
            "role": "assistant",
            "question": data.get("question", "Расскажите основную идею выбранной темы."),
            "domain": data.get("domain", domain),
            "source_refs": data.get("source_refs", [chunk.ref() for chunk in chunks]),
        }
    ]
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO interviews(domain, status, history_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (domain, "active", json.dumps(history, ensure_ascii=False), now, now),
        )
        interview_id = int(cur.lastrowid)
    return {"id": interview_id, "domain": domain, "history": history, "current_question": history[-1]["question"]}


def answer_interview(interview_id: int, user_answer: str) -> dict:
    with get_conn() as conn:
        interview = row_to_dict(conn.execute("SELECT * FROM interviews WHERE id = ?", (interview_id,)).fetchone())
    if not interview:
        raise ValueError("Собеседование не найдено.")
    if interview["status"] != "active":
        raise ValueError("Собеседование уже завершено.")
    history = interview["history"]
    last_question = next(
        (question for item in reversed(history) if item.get("role") == "assistant" for question in [_assistant_question(item)] if question),
        "",
    )
    if not last_question:
        raise ValueError("Не удалось определить последний вопрос собеседования.")
    chunks = search_context(f"{interview['domain']} {last_question} {user_answer}")
    if not chunks:
        raise ValueError("Не удалось найти релевантный фрагмент в материалах. Попробуйте выбрать другую тему или перестроить индекс.")

    prompt = f"""
Ты ведешь учебное собеседование по математическому анализу.

Домен: {interview['domain']}
История собеседования:
{json.dumps(history, ensure_ascii=False)}
Последний вопрос: {last_question}
Последний ответ пользователя:
{user_answer}

Контекст из материалов:
{format_context(chunks)}

Оцени последний ответ и выбери следующий вопрос. Проверяй точность определений, условий теорем, математических обозначений и логику рассуждения. Следующий вопрос должен оставаться в границах домена или соседней темы, явно связанной с доменом в предоставленных материалах.

Формулы в reference_answer и next_question пиши в LaTeX: \\(...\\) внутри строки и \\[...\\] для отдельных формул. Если reference_answer содержит мини-решение, разделяй логические блоки пустыми строками.

Выбери одну стратегию:
- clarify: уточнить ответ;
- ask_simpler: спросить то же проще;
- go_deeper: углубиться в тему;
- adjacent_topic: перейти к соседней теме;
- next_topic: перейти к следующей теме.

Верни строго JSON без Markdown:
{{
  "score": число от 0 до 100,
  "strengths": ["плюс 1", "плюс 2"],
  "weaknesses": ["минус 1", "минус 2"],
  "reference_answer": "как можно было ответить лучше",
  "next_strategy": "clarify",
  "next_question": "следующий вопрос ассистента",
  "source_refs": [
    {{"file": "имя файла", "page": номер страницы, "quote": "короткий фрагмент"}}
  ]
}}
""".strip()
    data, raw, unstructured = chat_json(prompt)
    if unstructured:
        raise ValueError("AI-ассистент вернул ответ в неожиданном формате. Ниже показан исходный ответ.\n" + raw)
    data.setdefault("source_refs", [chunk.ref() for chunk in chunks])
    model = InterviewStep(**data)
    step = model.model_dump() if hasattr(model, "model_dump") else model.dict()
    history.append({"role": "user", "answer": user_answer})
    history.append({"role": "assistant", **step})
    with get_conn() as conn:
        conn.execute(
            "UPDATE interviews SET history_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(history, ensure_ascii=False), datetime.utcnow().isoformat(), interview_id),
        )
        conn.execute(
            """
            INSERT INTO attempts(mode, task_id, domain, prompt, user_answer, score, result_json, created_at)
            VALUES (?, NULL, ?, ?, ?, ?, ?, ?)
            """,
            (
                "interview",
                interview["domain"],
                last_question,
                user_answer,
                step["score"],
                json.dumps(step, ensure_ascii=False),
                datetime.utcnow().isoformat(),
            ),
        )
    return {"id": interview_id, "history": history, "step": step, "current_question": step["next_question"]}


def finish_interview(interview_id: int) -> dict:
    with get_conn() as conn:
        interview = row_to_dict(conn.execute("SELECT * FROM interviews WHERE id = ?", (interview_id,)).fetchone())
    if not interview:
        raise ValueError("Собеседование не найдено.")
    history = interview["history"]
    assistant_steps = [item for item in history if item.get("role") == "assistant" and "score" in item]
    scores = [int(item["score"]) for item in assistant_steps]
    weaknesses = [weak for item in assistant_steps for weak in item.get("weaknesses", [])]
    strengths = [strong for item in assistant_steps for strong in item.get("strengths", [])]
    refs = []
    for item in assistant_steps:
        refs.extend(item.get("source_refs", []))
    report_model = InterviewReport(
        questions_count=len([item for item in history if item.get("role") == "assistant" and _assistant_question(item)]),
        average_score=round(sum(scores) / len(scores), 1) if scores else 0,
        strong_topics=strengths[:5],
        weak_topics=weaknesses[:5],
        mistakes=weaknesses[:8],
        recommendations=["Повторите источники, перечисленные ниже.", "Перепишите слабые ответы в виде короткого конспекта."],
        source_refs=refs[:8],
    )
    report = report_model.model_dump() if hasattr(report_model, "model_dump") else report_model.dict()
    with get_conn() as conn:
        conn.execute(
            "UPDATE interviews SET status = ?, report_json = ?, updated_at = ? WHERE id = ?",
            ("finished", json.dumps(report, ensure_ascii=False), datetime.utcnow().isoformat(), interview_id),
        )
    return {"id": interview_id, "report": report}
