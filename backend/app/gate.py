"""Защита административных функций и ограничение платных запросов.

Локальная Windows-версия работает как раньше: без `AGENTHUB_ADMIN_TOKEN` /
`AGENTHUB_PUBLIC` защита и лимиты отключены.

Публичное развёртывание (Railway, Linux):
  - административные функции требуют токен `AGENTHUB_ADMIN_TOKEN`
    (заголовок `X-Admin-Token` или `Authorization: Bearer <token>`);
  - платные обращения к модели ограничиваются по частоте (на один IP) и,
    опционально, по месячному бюджету расходов (`AGENTHUB_MAX_MONTHLY_COST_USD`).
"""
from __future__ import annotations

import hmac
import threading
import time
from datetime import datetime, timezone

from fastapi import Header, HTTPException, Request

from . import config
from . import repo

# Скользящее окно «один IP → времена запросов» (in-memory; достаточно для
# одного процесса Railway). При масштабировании на несколько реплик лимит
# следует заменить внешним хранилищем.
_window: dict[str, list[float]] = {}
_lock = threading.Lock()
_WINDOW_S = 60.0


def _const_compare(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def require_admin(
    x_admin_token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    """Зависимость FastAPI: разрешает запрос только с корректным токеном.

    Если `AGENTHUB_ADMIN_TOKEN` не задан — защита отключена (локальный режим).
    """
    token = config.admin_token()
    if not token:
        return

    provided = (x_admin_token or "").strip()
    if not provided and authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "bearer":
            provided = value.strip()

    if not provided or not _const_compare(provided, token):
        raise HTTPException(status_code=401, detail="Требуется административный токен.")


def limit_paid(request: Request) -> None:
    """Зависимость FastAPI: ограничение частоты платных обращений по IP."""
    limit = config.rate_limit_per_min()
    if limit <= 0:
        return

    ip = "unknown"
    if request.client and request.client.host:
        ip = request.client.host

    now = time.monotonic()
    with _lock:
        events = [t for t in _window.get(ip, []) if now - t < _WINDOW_S]
        if len(events) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Слишком много запросов. Повторите позже.",
            )
        events.append(now)
        _window[ip] = events


def enforce_spend_cap() -> None:
    """Блокировать платный вызов при достижении месячного бюджета расходов."""
    cap = config.max_monthly_cost_usd()
    if cap is None:
        return
    spent = repo.sum_cost_since(_month_start_iso())
    if spent >= cap:
        raise HTTPException(
            status_code=429,
            detail="Достигнут месячный лимит расходов на API.",
        )


def _month_start_iso() -> str:
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc).isoformat()
