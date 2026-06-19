from __future__ import annotations

from datetime import datetime
import json

from ..db import get_conn
from ..schemas import EvaluationResult
from .rag import format_context, search_context
from .yandex_ai import chat_json


MODE_LABELS = {
    "theory": "теоретический вопрос по математическому анализу",
}


def evaluate_answer(mode: str, domain: str, prompt: str, user_answer: str, task_id: int | None = None) -> dict:
    chunks = search_context(f"{domain} {prompt}")
    if not chunks:
        raise ValueError("Не удалось найти релевантный фрагмент в материалах. Попробуйте выбрать другую тему или перестроить индекс.")

    context = format_context(chunks)
    checks = {
        "theory": (
            "Учитывай полноту ответа, точность определений и формулировок теорем, корректность условий применимости, "
            "логическую связность доказательств или выводов, математические обозначения и отсутствие подмены понятий."
        ),
    }[mode]
    formatting = {
        "theory": (
            "В reference_answer дай компактный эталонный ответ: определения, ключевые утверждения, условия, "
            "основную идею доказательства или вычислительной схемы. Все формулы пиши в LaTeX: "
            "\\(...\\) внутри текста и \\[...\\] отдельными строками."
        ),
    }[mode]
    ai_prompt = f"""
Проверь ответ пользователя.

Тип задания: {MODE_LABELS[mode]}.
Домен: {domain}
Задание: {prompt}
Ответ пользователя: {user_answer}

Контекст из материалов:
{context}

{checks}

Требования к оформлению:
{formatting}

Верни строго JSON без Markdown:
{{
  "score": число от 0 до 100,
  "strengths": ["плюс 1", "плюс 2"],
  "weaknesses": ["минус 1", "минус 2"],
  "reference_answer": "улучшенный правильный ответ на русском языке; формулы оформлены в LaTeX",
  "source_refs": [
    {{"file": "имя файла", "page": номер страницы, "quote": "короткий релевантный фрагмент"}}
  ]
}}
""".strip()

    data, raw, unstructured = chat_json(ai_prompt)
    if unstructured:
        result = {
            "score": 0,
            "strengths": [],
            "weaknesses": [
                "AI-ассистент вернул неполный или невалидный JSON. Попробуйте повторить проверку; лимит ответа увеличен, а парсер стал устойчивее к LaTeX."
            ],
            "reference_answer": "Не удалось безопасно разобрать структурированный ответ AI. Сырой ответ скрыт, чтобы не показывать служебные JSON-поля вместо учебного разбора.",
            "source_refs": [chunk.ref() for chunk in chunks],
            "raw_response": raw,
            "unstructured": True,
        }
    else:
        data.setdefault("source_refs", [chunk.ref() for chunk in chunks])
        model = EvaluationResult(**data)
        result = model.model_dump() if hasattr(model, "model_dump") else model.dict()

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO attempts(mode, task_id, domain, prompt, user_answer, score, result_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mode,
                task_id,
                domain,
                prompt,
                user_answer,
                result.get("score"),
                json.dumps(result, ensure_ascii=False),
                datetime.utcnow().isoformat(),
            ),
        )
    return result
