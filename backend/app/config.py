"""Центральная конфигурация AI AgentHub.

Все параметры, отличающиеся между локальной Windows-версией и публичным
развёртыванием на Railway (Linux), вынесены сюда и читаются из переменных
окружения. Локальная версия работает без каких-либо переменных (значения по
умолчанию сохраняют прежнее поведение).

Переменные окружения:
  AGENTHUB_DATA_DIR / DATA_DIR
      Каталог данных (SQLite, вложения, артефакты, секреты). По умолчанию
      `backend/data`; на Railway указывает на подключённый том `/data`.
  PORT
      Порт, на котором Uvicorn принимает соединения (Railway задаёт сам).
  DEEPSEEK_API_KEY
      API-ключ DeepSeek. На Linux/Railway заменяет файловое DPAPI-хранилище
      (которое доступно только на Windows).
  AGENTHUB_DEMO_MODE
      1/true/yes/on — при отсутствии ключа отвечать отчётливо помеченным
      демонстрационным ответом вместо ошибки «ключ не настроен».
  AGENTHUB_ADMIN_TOKEN
      При задании включает защиту административных функций: запросы к ним
      требуют заголовок `X-Admin-Token` (или `Authorization: Bearer`).
  AGENTHUB_PUBLIC
      1/true/yes/on — явно включить публичный режим (ограничение платных
      запросов), даже если административный токен не задан.
  AGENTHUB_RATE_LIMIT_PER_MIN
      Лимит платных запросов в минуту на один IP. По умолчанию 20 в публичном
      режиме и 0 (отключено) в локальном.
  AGENTHUB_MAX_MONTHLY_COST_USD
      Опциональный месячный бюджет расходов (USD) на платные запросы. При
      достижении лимита новые платные обращения блокируются.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Каталог backend/ (не зависит от текущей рабочей директории).
BASE_DIR = Path(__file__).resolve().parent.parent


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in ("1", "true", "yes", "on")


def data_dir() -> Path:
    """Каталог данных (SQLite, вложения, артефакты, секреты)."""
    raw = os.environ.get("AGENTHUB_DATA_DIR") or os.environ.get("DATA_DIR")
    if raw and raw.strip():
        return Path(raw.strip())
    return BASE_DIR / "data"


def default_port() -> int:
    """Порт по умолчанию (Railway передаёт через PORT)."""
    raw = os.environ.get("PORT", "").strip()
    try:
        return int(raw)
    except ValueError:
        return 8000


def is_windows() -> bool:
    return sys.platform == "win32"


def deepseek_api_key() -> str | None:
    return (os.environ.get("DEEPSEEK_API_KEY") or "").strip() or None


def demo_mode() -> bool:
    """Демонстрационный режим (ответы без ключа, отчётливо помечены)."""
    return _truthy(os.environ.get("AGENTHUB_DEMO_MODE"))


def admin_token() -> str | None:
    """Токен защиты административных функций (пусто = защита отключена)."""
    return (os.environ.get("AGENTHUB_ADMIN_TOKEN") or "").strip() or None


def public_mode() -> bool:
    """Публичное развёртывание: включено ограничение платных запросов."""
    return bool(admin_token()) or _truthy(os.environ.get("AGENTHUB_PUBLIC"))


def rate_limit_per_min() -> int:
    """Лимит платных запросов в минуту на IP (0 = без ограничения)."""
    raw = os.environ.get("AGENTHUB_RATE_LIMIT_PER_MIN", "").strip()
    if raw == "":
        return 20 if public_mode() else 0
    try:
        return max(0, int(raw))
    except ValueError:
        return 20 if public_mode() else 0


def max_monthly_cost_usd() -> float | None:
    """Месячный бюджет расходов (USD) или None (без ограничения)."""
    raw = os.environ.get("AGENTHUB_MAX_MONTHLY_COST_USD", "").strip()
    if raw == "":
        return None
    try:
        value = float(raw)
        return value if value > 0 else None
    except ValueError:
        return None
