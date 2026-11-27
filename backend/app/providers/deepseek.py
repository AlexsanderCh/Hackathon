"""Адаптер DeepSeek (официальный OpenAI-совместимый API).

Документация: https://api-docs.deepseek.com/
Base URL: https://api.deepseek.com
Endpoint генерации: POST /chat/completions
Проверка доступности моделей (без генерации): GET /models

Используются только документированные endpoints; собственные адреса не
придумываются. Сетевые вызовы — через стандартный `urllib` (без новых
зависимостей).
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

BASE_URL = "https://api.deepseek.com"
TIMEOUT_S = 60.0


class DeepSeekError(Exception):
    """Ошибка обращения к DeepSeek API с категорией и (опц.) HTTP-кодом."""

    def __init__(self, message: str, status: int | None = None, kind: str = "api"):
        super().__init__(message)
        self.status = status
        self.kind = kind  # auth | rate_limit | server | network | api


def _request_json(
    path: str, api_key: str, method: str = "GET", payload: dict | None = None
) -> dict:
    url = BASE_URL + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {api_key}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")
        except Exception:
            detail = ""
        _raise_http_error(e.code, detail)
    except urllib.error.URLError as e:
        raise DeepSeekError(f"Сетевая ошибка: {e.reason}", kind="network") from e
    except (TimeoutError, OSError) as e:
        raise DeepSeekError(f"Ошибка соединения: {e}", kind="network") from e
    return {}


def _raise_http_error(code: int, raw_detail: str) -> None:
    try:
        detail = json.loads(raw_detail)
    except Exception:
        detail = raw_detail
    msg = ""
    if isinstance(detail, dict):
        err = detail.get("error")
        if isinstance(err, dict):
            msg = err.get("message") or ""
        elif isinstance(err, str):
            msg = err
        if not msg:
            msg = detail.get("message") or ""
    if not msg:
        msg = (str(detail)[:400] or f"HTTP {code}")
    if code in (401, 403):
        kind = "auth"
    elif code == 429:
        kind = "rate_limit"
    elif code >= 500:
        kind = "server"
    else:
        kind = "api"
    raise DeepSeekError(f"DeepSeek API {code}: {msg}", status=code, kind=kind)


def list_models(api_key: str) -> list[str]:
    """Доступные модели (проверка соединения БЕЗ платной генерации)."""
    data = _request_json("/models", api_key)
    return sorted(m["id"] for m in data.get("data", []) if m.get("id"))


def chat_completion(api_key: str, model: str, messages: list[dict], tools: list[dict] | None = None) -> dict:
    """Один запрос POST /chat/completions.

    При передаче `tools` (function calling) в ответе может быть `tool_calls`.

    Возвращает:
      content       — текст ответа модели (может быть пустым при tool_calls);
      tool_calls    — список вызовов инструментов [{id, type, function:{name, arguments}}];
      model         — фактическое имя модели из ответа;
      duration_ms   — длительность запроса;
      usage         — входные/выходные/кэшированные токены из ответа.
    """
    started = time.monotonic()
    payload: dict = {"model": model, "messages": messages, "stream": False}
    if tools:
        payload["tools"] = tools
    data = _request_json(
        "/chat/completions",
        api_key,
        method="POST",
        payload=payload,
    )
    duration_ms = int((time.monotonic() - started) * 1000)

    content = ""
    tool_calls: list[dict] = []
    choices = data.get("choices") or []
    if choices and isinstance(choices[0], dict):
        msg = choices[0].get("message") or {}
        content = msg.get("content") or ""
        tool_calls = msg.get("tool_calls") or []

    usage = data.get("usage") or {}
    return {
        "content": content,
        "tool_calls": tool_calls,
        "model": data.get("model") or model,
        "duration_ms": duration_ms,
        "usage": {
            "input_tokens": int(usage.get("prompt_tokens") or 0),
            "output_tokens": int(usage.get("completion_tokens") or 0),
            # Автоматическое кэширование контекста DeepSeek (попадания в кэш).
            "cached_tokens": int(usage.get("prompt_cache_hit_tokens") or 0),
        },
    }
