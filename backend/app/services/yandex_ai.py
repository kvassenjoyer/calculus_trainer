from __future__ import annotations

import json
import re
from typing import Any

from ..config import get_settings


LATEX_COMMAND_NAMES = (
    "alpha", "beta", "gamma", "delta", "epsilon", "varepsilon", "zeta", "eta", "theta", "vartheta",
    "iota", "kappa", "lambda", "mu", "nu", "xi", "pi", "rho", "sigma", "tau", "upsilon", "phi",
    "varphi", "chi", "psi", "omega", "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi", "Sigma",
    "Upsilon", "Phi", "Psi", "Omega", "frac", "dfrac", "tfrac", "sqrt", "sin", "cos", "tan", "tg",
    "ctg", "arcsin", "arccos", "arctan", "ln", "log", "exp", "times", "cdot", "le", "ge", "leq",
    "geq", "neq", "approx", "sim", "simeq", "equiv", "to", "rightarrow", "leftarrow", "Rightarrow",
    "max", "min", "sup", "inf", "det", "dim", "lim", "sum", "prod", "int", "iint", "iiint", "oint",
    "mathrm", "text", "operatorname", "left", "right", "begin", "end", "cdots", "ldots", "infty",
    "partial", "nabla", "vec", "overline", "hat", "dot",
)


DOMAIN_GUARD = (
    "Ты учебный AI-ассистент по математическому анализу. Используй только контекст из предоставленных PDF-материалов. "
    "Не добавляй темы вне контекста, сохраняй обозначения, терминологию и условия теорем из материалов. "
    "Если контекста недостаточно, прямо напиши: "
    "'В предоставленных материалах недостаточно информации для уверенного ответа'. "
    "Все ответы должны быть на русском языке. "
    "Формулы записывай в LaTeX: короткие формулы внутри \\(...\\), отдельные важные формулы внутри \\[...\\]. "
    "Не пиши формулы как сырой текст вида x_n или integral; используй LaTeX-обозначения вроде \\(x_n\\), \\(\\int_a^b f(x)\\,dx\\), \\(\\lim_{n \\to \\infty} x_n\\)."
)


class AIClientError(RuntimeError):
    pass


def _client():
    settings = get_settings()
    if not settings.yandex_cloud_api_key:
        raise AIClientError(
            "Не удалось получить ответ AI-ассистента. Проверьте YANDEX_CLOUD_API_KEY, "
            "YANDEX_CLOUD_FOLDER и подключение к интернету."
        )
    try:
        from openai import OpenAI
    except ModuleNotFoundError as exc:
        raise AIClientError("Не установлен OpenAI SDK. Выполните: pip install -r backend/requirements.txt") from exc
    return OpenAI(api_key=settings.yandex_cloud_api_key, base_url=settings.openai_base_url)


def chat_text(prompt: str, system: str = DOMAIN_GUARD) -> str:
    settings = get_settings()
    try:
        response = _client().chat.completions.create(
            model=settings.yandex_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=settings.ai_temperature,
            max_tokens=settings.ai_max_tokens,
        )
    except Exception as exc:
        if isinstance(exc, AIClientError):
            raise
        raise AIClientError(
            "Не удалось получить ответ AI-ассистента. Проверьте YANDEX_CLOUD_API_KEY, "
            "YANDEX_CLOUD_FOLDER и подключение к интернету."
        ) from exc
    return response.choices[0].message.content or ""


def chat_json(prompt: str, system: str = DOMAIN_GUARD) -> tuple[dict[str, Any], str, bool]:
    raw = chat_text(prompt, system=system)
    parsed = _parse_json(raw)
    if parsed is not None:
        return parsed, raw, False

    retry_prompt = (
        "Предыдущий ответ был невалидным или неполным JSON. Верни только один короткий JSON-объект без Markdown, "
        "без пояснений до или после. Внутри JSON экранируй все обратные слэши в LaTeX: "
        "пиши \\\\( ... \\\\), \\\\[ ... \\\\], \\\\frac, \\\\lambda.\n\n"
        f"Исходная задача:\n{prompt}\n\n"
        f"Предыдущий ответ:\n{raw}"
    )
    retry_raw = chat_text(retry_prompt, system=system)
    retry_parsed = _parse_json(retry_raw)
    if retry_parsed is not None:
        return retry_parsed, retry_raw, False
    return {"raw_response": retry_raw, "unstructured": True}, retry_raw, True


def _parse_json(raw: str) -> dict[str, Any] | None:
    text = _strip_markdown_fence(raw)
    for candidate in _json_candidates(text):
        for repaired in (
            _escape_latex_json_backslashes(candidate),
            candidate,
            _escape_invalid_json_backslashes(candidate),
            _close_truncated_json(candidate),
        ):
            try:
                value = json.loads(repaired)
                return value if isinstance(value, dict) else None
            except json.JSONDecodeError:
                continue
    return None


def _strip_markdown_fence(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text, flags=re.I).strip()
        text = re.sub(r"```$", "", text).strip()
    return text


def _json_candidates(text: str) -> list[str]:
    candidates = [text]
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidates.append(text[start : end + 1])
    elif start >= 0:
        candidates.append(text[start:])
    return list(dict.fromkeys(candidate.strip() for candidate in candidates if candidate.strip()))


def _escape_invalid_json_backslashes(text: str) -> str:
    # AI often writes LaTeX inside JSON as \(...\), \frac, \lambda.
    # JSON only allows a small set of escapes, so preserve valid escapes and double the rest.
    return _escape_latex_json_backslashes(text)


def _escape_latex_json_backslashes(text: str) -> str:
    result: list[str] = []
    i = 0
    valid_json_escapes = set('"\\/bfnrtu')

    while i < len(text):
        char = text[i]
        if char != "\\":
            result.append(char)
            i += 1
            continue

        start = i
        while i < len(text) and text[i] == "\\":
            i += 1
        count = i - start
        next_char = text[i] if i < len(text) else ""

        needs_extra = count % 2 == 1 and (
            next_char not in valid_json_escapes or _starts_latex_command(text, i) or next_char in " ()[]{}"
        )
        result.append("\\" * (count + 1 if needs_extra else count))

    return "".join(result)


def _starts_latex_command(text: str, index: int) -> bool:
    return any(text.startswith(command, index) for command in LATEX_COMMAND_NAMES)


def _close_truncated_json(text: str) -> str:
    repaired = _escape_invalid_json_backslashes(text.rstrip())
    in_string = False
    escaped = False
    stack: list[str] = []

    for char in repaired:
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "{":
            stack.append("}")
        elif char == "[":
            stack.append("]")
        elif char in "}]":
            if stack and stack[-1] == char:
                stack.pop()

    if in_string:
        repaired += '"'
    while stack:
        closer = stack.pop()
        if repaired.endswith(","):
            repaired = repaired[:-1]
        repaired += closer
    return repaired
