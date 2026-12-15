"""
LimitApp Gemini AI Solver - Integration with Google Gemini API
Creator: Нарницкий Роман (Syrok)
Provides AI-powered detailed educational solutions, step-by-step calculus explanations,
multimodal image recognition (OCR of limits from photos), and interactive solution verification.
"""

from typing import Dict, Any, Optional
import base64
import json
import re
import httpx


GEMINI_MODELS = [
    ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite (Быстрая и экономичная)"),
    ("gemini-3.8-flash", "Gemini 3.8 Flash (Продвинутый анализ)"),
    ("gemini-4-hydrogen", "Gemini 4 Hydrogen (Новейшая модель)"),
]

DEFAULT_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]


def _normalize_model(model: str) -> str:
    valid_ids = {m[0] for m in GEMINI_MODELS} | set(FALLBACK_MODELS)
    return model if model in valid_ids else DEFAULT_MODEL


def _response_text(data: dict) -> tuple[Optional[str], Optional[str]]:
    candidates = data.get("candidates") or []
    for candidate in candidates:
        content = candidate.get("content") or {}
        parts = content.get("parts") or []
        text = "".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict) and not part.get("thought")
        ).strip()
        if text:
            return text, None

    feedback = data.get("promptFeedback") or {}
    reason = feedback.get("blockReason")
    if reason:
        return None, f"Запрос заблокирован фильтром Gemini: {reason}."
    for candidate in candidates:
        reason = candidate.get("finishReason")
        if reason and reason != "STOP":
            return None, f"Gemini не вернул текст (причина: {reason})."
    return None, "Gemini вернул пустой ответ."


def _generate_content(
    payload: dict,
    api_key: str,
    model: str,
    timeout: float,
) -> tuple[Optional[str], Optional[str], Optional[int]]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                url,
                json=payload,
                headers={"x-goog-api-key": api_key.strip()},
            )
    except httpx.TimeoutException:
        return None, f"Таймаут соединения с {model}.", None
    except httpx.RequestError as exc:
        return None, f"Ошибка подключения к {model}: {exc}", None

    try:
        data = response.json()
    except ValueError:
        data = {}

    if response.status_code != 200:
        api_error = data.get("error", {}) if isinstance(data, dict) else {}
        message = api_error.get("message") or response.text[:300] or "Неизвестная ошибка API."
        return None, f"Ошибка Gemini API ({response.status_code}): {message}", response.status_code

    if not isinstance(data, dict):
        return None, "Gemini вернул ответ в неожиданном формате.", None
    text, error = _response_text(data)
    return text, error, None


def _generate_with_fallback(
    payload: dict,
    api_key: str,
    model: str,
    timeout: float,
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    models_to_try = [_normalize_model(model)]
    models_to_try.extend(m for m in FALLBACK_MODELS if m not in models_to_try)
    last_error = ""

    for target_model in models_to_try:
        text, error, status_code = _generate_content(payload, api_key, target_model, timeout)
        if text:
            return text, target_model, None
        last_error = error or "Gemini вернул пустой ответ."
        if status_code is not None and status_code not in (404, 429, 500, 502, 503, 504):
            return None, None, last_error

    return None, None, last_error


def build_math_prompt(expr: str, var: str, point: str, direction: str) -> str:
    """Builds an educational prompt for mathematical analysis of limits."""
    dir_str = "двусторонний"
    dir_math = f"{var} → {point}"
    if direction == "+":
        dir_str = "справа (правосторонний)"
        dir_math = f"{var} → {point}⁺"
    elif direction == "-":
        dir_str = "слева (левосторонний)"
        dir_math = f"{var} → {point}⁻"

    return f"""Ты — преподаватель высшей математики и эксперт по математическому анализу.
Твоя задача — подробно, строго и понятно для студента решить математический предел:

Задание:
lim ({dir_math}) [ {expr} ]
Направление стремления: {dir_str}

Требования к ответу:
1. Запиши исходный предел в красивом математическом виде.
2. Проведи анализ подстановки точки {point}: определи, возникает ли неопределенность (например, [0/0], [∞/∞], [1^∞], [0·∞], [∞-∞] и т.д.).
3. Подробно объясни теоремы и методы раскрытия:
   - Если применяется Правило Лопиталя: покажи производные числителя и знаменателя отдельно.
   - Если применяются эквивалентности или первый/второй замечательные пределы: выпиши конкретные формулы эквивалентности.
   - Если применяется разложение Тейлора: покажи формулы разложения до малых порядка o().
4. Опиши геометрический и физический смысл поведения функции вблизи точки {point} (поведение графика, асимптота, выколотая точка или скачок).
5. Напиши четкий финальный ответ жирным шрифтом: **Ответ: ...**

Используй чистый структурированный Markdown с формулами в $...$ и заголовками шагов. Пиши понятно, дружелюбно и академически строго на русском языке."""


def solve_limit_with_gemini(
    expr: str,
    var: str = "x",
    point: str = "0",
    direction: str = "+-",
    api_key: str = "",
    model: str = DEFAULT_MODEL,
    timeout: float = 35.0,
) -> Dict[str, Any]:
    """
    Solves math limit via Google Gemini API with automatic fallback to alternative models.
    """
    if not api_key or not api_key.strip():
        return {
            "success": False,
            "error": "API ключ Google Gemini не указан. Введите бесплатный ключ в настройках (кнопка шестеренки).",
        }

    prompt = build_math_prompt(expr, var, point, direction)
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 2800},
    }
    text, used_model, error = _generate_with_fallback(payload, api_key, model, timeout)
    if text:
        return {"success": True, "text": text, "model": used_model}

    return {
        "success": False,
        "error": f"Не удалось получить ответ от Gemini API. Причина: {error}",
    }


def recognize_limit_from_image(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    api_key: str = "",
    model: str = DEFAULT_MODEL,
    timeout: float = 30.0,
) -> Dict[str, Any]:
    """
    Multimodal OCR: extracts mathematical limit expression, variable, point, and direction
    from an image or photo of handwriting/textbook.
    """
    if not api_key or not api_key.strip():
        return {
            "success": False,
            "error": "API ключ Google Gemini не указан. Задайте ключ в настройках приложения.",
        }

    b64_data = base64.b64encode(image_bytes).decode("utf-8")

    prompt = """Ты — высокоточный OCR-инструмент и эксперт по математическому анализу.
Проанализируй изображение и извлеки из него математический предел (lim).
Определи:
1. Математическую функцию f(x) (в формате, пригодном для калькулятора, например: sin(x)/x, (1-cos(x))/x^2, (1+1/x)^x)
2. Переменную предела (обычно x, n, t, y)
3. Предельную точку (например: 0, oo, -oo, 1, pi, pi/2, e)
4. Направление стремления (+- если двусторонний, + если справа, - если слева)

Верни СТРОГО валидный JSON следующей структуры, без лишнего текста:
```json
{
  "expr": "...",
  "var": "x",
  "point": "0",
  "direction": "+-"
}
```"""

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": b64_data,
                        }
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 600,
        }
    }

    payload["generationConfig"]["responseMimeType"] = "application/json"
    raw_text, used_model, error = _generate_with_fallback(payload, api_key, model, timeout)
    if raw_text:
        try:
            parsed_json = json.loads(raw_text)
        except json.JSONDecodeError:
            match = re.search(r"\{[^{}]*\"expr\"[^{}]*\}", raw_text, re.DOTALL)
            if not match:
                return {"success": False, "error": "Gemini вернул ответ не в формате JSON."}
            try:
                parsed_json = json.loads(match.group(0))
            except json.JSONDecodeError as exc:
                return {"success": False, "error": f"Не удалось разобрать JSON от Gemini: {exc}"}

        if not isinstance(parsed_json, dict) or not parsed_json.get("expr"):
            return {"success": False, "error": "В ответе Gemini отсутствует распознанная формула."}
        return {
            "success": True,
            "expr": str(parsed_json.get("expr", "")).strip(),
            "var": str(parsed_json.get("var", "x")).strip() or "x",
            "point": str(parsed_json.get("point", "0")).strip() or "0",
            "direction": str(parsed_json.get("direction", "+-")).strip() or "+-",
            "model": used_model,
        }

    return {
        "success": False,
        "error": f"Не удалось распознать предел на изображении: {error}",
    }


def check_user_solution(
    expr: str,
    var: str,
    point: str,
    direction: str,
    user_solution_step: str,
    api_key: str = "",
    model: str = DEFAULT_MODEL,
    timeout: float = 25.0,
) -> Dict[str, Any]:
    """
    AI Tutor feature: evaluates student's manual solution attempt,
    flags lost minuses, illegal algebraic substitutions, and gives actionable hints.
    """
    if not api_key or not api_key.strip():
        return {
            "success": False,
            "error": "Для работы AI-репетитора требуется указать бесплатный ключ Gemini API.",
        }

    prompt = f"""Ты — чуткий преподаватель математического анализа и репетитор.
Студент решает следующий предел:
lim ({var} → {point}) [ {expr} ]

Студент прислал свой ход решения или ответ:
\"\"\"{user_solution_step}\"\"\"

Твоя задача как репетитора:
1. Оценить правильность хода мысли студента (Верно / Содержит ошибку / Частично верно).
2. Если есть ошибка, точно и доброжелательно укажи на неё (например: потерянный минус, неправильно взятая производная, незаконное применение эквивалентности не в окрестности нуля, деление на ноль).
3. Дай студенту подсказку, как исправить эту строчку и продвинуться к верному ответу.
4. Отвечай кратко, понятно и ободряюще на русском языке в Markdown."""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1200},
    }
    text, used_model, error = _generate_with_fallback(payload, api_key, model, timeout)
    if text:
        return {"success": True, "review": text, "model": used_model}
    return {"success": False, "error": f"Ошибка проверки решения: {error}"}
