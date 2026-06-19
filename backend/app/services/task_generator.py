from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import re

from ..db import get_conn, insert_task
from ..schemas import TestQuestion
from .rag import domain_queries, format_context, search_context, search_context_for_domain
from .yandex_ai import chat_json


MODE_LABELS = {
    "theory": "теоретический вопрос",
}


def generate_task(mode: str, domain: str, base_prompt: str | None = None) -> dict:
    query = f"{domain} {base_prompt or ''}".strip()
    if base_prompt:
        chunks = search_context(query)
        source_query = query
    else:
        chunks, source_query = search_context_for_domain(domain, "математический анализ экзамен")
    if not chunks:
        raise ValueError("Не удалось найти релевантный фрагмент в материалах. Попробуйте выбрать другую тему или перестроить индекс.")

    ai_prompt = f"""
Сгенерируй новый учебный вопрос по математическому анализу.

Тип задания: {MODE_LABELS[mode]}
Домен: {domain}
Базовое задание для аналогии: {base_prompt or "нет, выбери по контексту"}
Ориентир для поиска контекста: {source_query}

Контекст из материалов:
{format_context(chunks)}

Требования:
1. Задание должно оставаться строго внутри контекста.
2. Используй обозначения и формулировки из материалов.
3. Не добавляй тем, которых нет в контексте.
4. Вопрос должен проверять понимание определений, теорем, условий применимости или идеи доказательства.
5. Формулы пиши в LaTeX: \\(...\\) внутри строки и \\[...\\] для отдельных формул.

Верни строго JSON без Markdown:
{{
  "domain": "название домена",
  "title": "краткое название",
  "prompt": "текст задания",
  "source_refs": [
    {{"file": "имя файла", "page": номер страницы, "quote": "короткий фрагмент"}}
  ]
}}
""".strip()
    data, raw, unstructured = chat_json(ai_prompt)
    if unstructured:
        raise ValueError("AI-ассистент вернул ответ в неожиданном формате. Ниже показан исходный ответ.\n" + raw)

    data.setdefault("domain", domain)
    data.setdefault("title", data.get("prompt", "Сгенерированное задание")[:100])
    data.setdefault("source_refs", [chunk.ref() for chunk in chunks])
    with get_conn() as conn:
        task_id = insert_task(
            conn,
            mode=mode,
            domain=data["domain"],
            title=data["title"],
            prompt=data["prompt"],
            source_file=None,
            source_page=None,
            is_generated=True,
            metadata={"source_refs": data["source_refs"], "base_prompt": base_prompt},
        )
        conn.execute(
            """
            INSERT INTO generations(kind, domain, prompt, result_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("task", domain, base_prompt, json.dumps(data, ensure_ascii=False), datetime.utcnow().isoformat()),
        )
    return {"id": task_id, "mode": mode, **data, "is_generated": 1}


def _question_key(question: dict) -> str:
    text = str(question.get("question") or "")
    return re.sub(r"[\W_]+", "", text.casefold())[:180]


def generate_test(domain: str, difficulty: str, source_query: str | None = None, avoid_questions: list[str] | None = None) -> dict:
    if source_query:
        chunks = search_context(source_query)
        if not chunks:
            chunks, source_query = search_context_for_domain(domain, "математический анализ экзамен")
    else:
        chunks, source_query = search_context_for_domain(domain, "математический анализ экзамен")
    if not chunks:
        raise ValueError("Не удалось найти релевантный фрагмент в материалах. Попробуйте выбрать другую тему или перестроить индекс.")
    avoid_block = ""
    if avoid_questions:
        avoid_items = "\n".join(f"- {item}" for item in avoid_questions[-12:])
        avoid_block = f"\nНе повторяй эти уже сгенерированные вопросы:\n{avoid_items}\n"
    ai_prompt = f"""
Сгенерируй один тестовый вопрос по математическому анализу.

Домен: {domain}
Сложность: {difficulty}
Ориентир для поиска контекста: {source_query}
{avoid_block}

Контекст из материалов:
{format_context(chunks)}

Требования:
1. Вопрос должен строго находиться внутри выбранного раздела или найденного контекста.
2. Используй обозначения и формулировки из материалов.
3. Должно быть ровно 4 варианта ответа.
4. Только один вариант должен быть правильным.
5. Неправильные варианты должны быть правдоподобными.
6. Не используй темы, которых нет в контексте.
7. Вопрос должен отличаться от уже перечисленных вопросов, если они есть.
8. Формулы в вопросе, вариантах и объяснении пиши в LaTeX: \\(...\\) внутри строки и \\[...\\] для отдельных формул.

Верни строго JSON без Markdown:
{{
  "domain": "название домена",
  "question": "текст вопроса",
  "options": [
    {{"id": "A", "text": "вариант A"}},
    {{"id": "B", "text": "вариант B"}},
    {{"id": "C", "text": "вариант C"}},
    {{"id": "D", "text": "вариант D"}}
  ],
  "correct_option_id": "A",
  "explanation": "краткое объяснение правильного ответа",
  "source_refs": [
    {{"file": "имя файла", "page": номер страницы, "quote": "короткий фрагмент"}}
  ]
}}
""".strip()
    data, raw, unstructured = chat_json(ai_prompt)
    if unstructured:
        raise ValueError("AI-ассистент вернул ответ в неожиданном формате. Ниже показан исходный ответ.\n" + raw)
    data.setdefault("source_refs", [chunk.ref() for chunk in chunks])
    model = TestQuestion(**data)
    question = model.model_dump() if hasattr(model, "model_dump") else model.dict()
    option_ids = [option.get("id") for option in question["options"]]
    if len(option_ids) != 4 or len(set(option_ids)) != 4 or question["correct_option_id"] not in option_ids:
        raise ValueError("AI-ассистент вернул некорректный тест: должно быть 4 варианта и ровно 1 правильный.")
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO generations(kind, domain, prompt, result_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("test", domain, difficulty, json.dumps(question, ensure_ascii=False), datetime.utcnow().isoformat()),
        )
    return question


def generate_tests(domain: str, difficulty: str, count: int) -> dict:
    if count not in {5, 10, 20}:
        raise ValueError("Количество вопросов должно быть 5, 10 или 20.")

    questions: list[dict] = []
    errors: list[str] = []
    seen_keys: set[str] = set()
    planned_queries = domain_queries(domain, "математический анализ экзамен")

    for start in range(0, count, 5):
        batch_size = min(5, count - start)
        avoid_questions = [question["question"] for question in questions if question.get("question")]
        with ThreadPoolExecutor(max_workers=batch_size) as executor:
            futures = []
            for offset in range(batch_size):
                query = planned_queries[(start + offset) % len(planned_queries)] if planned_queries else None
                futures.append(executor.submit(generate_test, domain, difficulty, query, avoid_questions))
            for future in as_completed(futures):
                try:
                    question = future.result()
                    key = _question_key(question)
                    if key and key in seen_keys:
                        errors.append("AI-ассистент сгенерировал повторяющийся вопрос; повтор пропущен.")
                        continue
                    if key:
                        seen_keys.add(key)
                    questions.append(question)
                except Exception as exc:
                    errors.append(str(exc))

        if errors and not questions:
            raise ValueError(errors[0])

    attempts = 0
    while len(questions) < count and attempts < count * 2:
        attempts += 1
        avoid_questions = [question["question"] for question in questions if question.get("question")]
        query = planned_queries[(len(questions) + attempts) % len(planned_queries)] if planned_queries else None
        try:
            question = generate_test(domain, difficulty, query, avoid_questions)
            key = _question_key(question)
            if key and key in seen_keys:
                errors.append("AI-ассистент повторил вопрос при доборе; повтор пропущен.")
                continue
            if key:
                seen_keys.add(key)
            questions.append(question)
        except Exception as exc:
            errors.append(str(exc))

    if len(questions) < count:
        raise ValueError(
            f"Удалось сгенерировать только {len(questions)} из {count} вопросов. "
            f"Последняя ошибка: {errors[-1] if errors else 'неизвестная ошибка'}"
        )

    return {"questions": questions[:count]}
