from __future__ import annotations

import re
from dataclasses import dataclass


FIRST_HALF_DOMAIN = "Вопросы 1-7"
SECOND_HALF_DOMAIN = "Вопросы 8-14"


FALLBACK_QUESTIONS = [
    (
        FIRST_HALF_DOMAIN,
        "Числовые ряды. Необходимый признак сходимости ряда. Критерий Коши. Свойства сходящихся рядов.",
    ),
    (
        FIRST_HALF_DOMAIN,
        "Признаки сходимости рядов с неотрицательными членами.",
    ),
    (
        FIRST_HALF_DOMAIN,
        "Свойства абсолютно сходящихся рядов. Условная сходимость. Теорема Римана. Признаки сходимости Лейбница, Дирихле и Абеля.",
    ),
    (
        FIRST_HALF_DOMAIN,
        "Функциональные последовательности и ряды. Равномерная сходимость. Критерий Коши. Признаки равномерной сходимости.",
    ),
    (
        FIRST_HALF_DOMAIN,
        "Свойства равномерно сходящихся последовательностей и рядов.",
    ),
    (
        FIRST_HALF_DOMAIN,
        "Степенные ряды. Теоремы Абеля. Радиус и круг сходимости степенного ряда.",
    ),
    (
        FIRST_HALF_DOMAIN,
        "Разложение функции в ряд Тейлора. Ряды Тейлора основных элементарных функций.",
    ),
    (
        SECOND_HALF_DOMAIN,
        "Свойства собственных интегралов, зависящих от параметра.",
    ),
    (
        SECOND_HALF_DOMAIN,
        "Несобственные интегралы, зависящие от параметра. Равномерная сходимость. Признак Вейерштрасса равномерной сходимости. Признаки Абеля и Дирихле.",
    ),
    (
        SECOND_HALF_DOMAIN,
        "Свойства несобственных интегралов, зависящих от параметра.",
    ),
    (
        SECOND_HALF_DOMAIN,
        "Гамма- и бета-функции.",
    ),
    (
        SECOND_HALF_DOMAIN,
        "Тригонометрический ряд Фурье. Минимальное свойство коэффициентов ряда Фурье. Теорема Римана. Признак Дини и его следствие. Ряды Фурье четных и нечетных периодических функций. Комплексная форма записи ряда Фурье.",
    ),
    (
        SECOND_HALF_DOMAIN,
        "Интеграл Фурье. Сходимость интеграла Фурье. Преобразование Фурье и его свойства. Свертка. Преобразование Фурье свертки. Теорема Планшереля. Теорема Котельникова.",
    ),
    (
        SECOND_HALF_DOMAIN,
        "Формула Стирлинга.",
    ),
]


@dataclass
class ParsedTask:
    mode: str
    domain: str
    title: str
    prompt: str
    source_page: int
    metadata: dict


def normalize_text(text: str) -> str:
    text = text.replace("\u00ad", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def domain_for_number(number: int | None, fallback_index: int) -> str:
    effective = number or fallback_index
    return FIRST_HALF_DOMAIN if effective <= 7 else SECOND_HALF_DOMAIN


def _split_numbered_items(text: str) -> list[tuple[int | None, str]]:
    lines = [line.strip(" \t-\u2022") for line in text.splitlines()]
    joined = "\n".join(line for line in lines if line)
    pattern = r"(?:^|\n)\s*(?P<number>\d{1,2})[\).]\s+"
    matches = list(re.finditer(pattern, joined))
    items: list[tuple[int | None, str]] = []

    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(joined)
        item = _clean_question_text(joined[match.end() : end])
        if _looks_like_question(item):
            items.append((int(match.group("number")), item))

    if len(items) >= 8:
        return items

    sentence_pattern = r"(?<=[.!?])\s+(?=[А-ЯЁA-Z][^.!?]{20,})"
    return [
        (None, _clean_question_text(item))
        for item in re.split(sentence_pattern, joined)
        if _looks_like_question(_clean_question_text(item))
    ]


def _clean_question_text(text: str) -> str:
    text = normalize_text(text)
    text = re.sub(r"^(?:вопрос|билет)\s*\d{0,2}[:.\s-]*", "", text, flags=re.I)
    text = re.sub(r"^теоретический\s+вопрос[:.\s-]*", "", text, flags=re.I)
    return normalize_text(text)


def _looks_like_question(item: str) -> bool:
    if len(item) < 25:
        return False
    low = item.lower()
    noise = [
        "математический анализ",
        "экзаменационные вопросы",
        "вопросы к экзамену",
        "4 семестр",
    ]
    if any(low.strip(" .:-") == phrase for phrase in noise):
        return False
    letters = re.findall(r"[A-Za-zА-Яа-яЁё]", item)
    return len(letters) >= 15


def _page_for_text(item: str, pages: list[tuple[int, str]]) -> int:
    key = normalize_text(item)[:80].lower()
    for page_num, page_text in pages:
        if key and key in normalize_text(page_text).lower():
            return page_num
    return pages[0][0] if pages else 1


def _task_title(prompt: str, source_number: int | None) -> str:
    clean_prompt = re.sub(r"\s+", " ", prompt).strip()
    prefix = f"№{source_number}. " if source_number else ""
    return f"{prefix}{clean_prompt[:100]}"


def parse_exam_tasks(pages: list[tuple[int, str]]) -> list[ParsedTask]:
    full = normalize_text("\n\n".join(text for _, text in pages))
    items = _split_numbered_items(full)
    tasks: list[ParsedTask] = []

    for index, (source_number, item) in enumerate(items, start=1):
        if source_number is not None and not 1 <= source_number <= 14:
            continue
        domain = domain_for_number(source_number, index)
        metadata = {"parser": "pdf"}
        if source_number:
            metadata["source_number"] = source_number
        tasks.append(
            ParsedTask(
                mode="theory",
                domain=domain,
                title=_task_title(item, source_number),
                prompt=item,
                source_page=_page_for_text(item, pages),
                metadata=metadata,
            )
        )
        if len(tasks) >= 14:
            break

    if len(tasks) < 14:
        tasks = _fallback_tasks()

    return _number_tasks(_deduplicate(tasks))


def _fallback_tasks() -> list[ParsedTask]:
    return [
        ParsedTask(
            mode="theory",
            domain=domain,
            title=f"№{index}. {prompt[:96]}",
            prompt=prompt,
            source_page=1,
            metadata={"parser": "fallback_from_exam_spec", "source_number": index},
        )
        for index, (domain, prompt) in enumerate(FALLBACK_QUESTIONS, start=1)
    ]


def _deduplicate(tasks: list[ParsedTask]) -> list[ParsedTask]:
    seen: set[str] = set()
    result: list[ParsedTask] = []
    for task in tasks:
        key = re.sub(r"\W+", "", task.prompt.lower())[:140]
        if key in seen:
            continue
        seen.add(key)
        result.append(task)
    return result


def _number_tasks(tasks: list[ParsedTask]) -> list[ParsedTask]:
    numbered: list[ParsedTask] = []
    for source_order, task in enumerate(tasks, start=1):
        metadata = {**task.metadata, "source_order": source_order}
        numbered.append(
            ParsedTask(
                mode=task.mode,
                domain=task.domain,
                title=task.title,
                prompt=task.prompt,
                source_page=task.source_page,
                metadata=metadata,
            )
        )
    return numbered
