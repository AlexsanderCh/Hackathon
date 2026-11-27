"""Обновляемый каталог ИИ-моделей по провайдерам.

Каждая модель хранит: провайдера, отображаемое имя, точный API-идентификатор,
статус, семейство, источник и поле проверки (`checked`, пусто до этапа 3A),
список возможностей (только достоверно известных — сейчас пусто).

Статусы:
  current     — актуальная (предлагается для новых агентов)
  legacy      — устаревшая (распознаётся для существующих агентов, не предлагается новым)
  unavailable — известна, но недоступна
  unverified  — не проверена (нужна проверка через API-ключ на этапе 3A)

При подключении API (этап 3A) каталог можно обновлять по данным провайдера.
Без API-ключа используется этот локальный каталог.
"""
from __future__ import annotations

# Дата последнего обновления ЛОКАЛЬНОГО каталога (используется в "updated_at").
# НЕ дата проверки API-идентификаторов по официальной документации: независимая
# сверка в этой сессии не выполнялась (сеть недоступна), поэтому поле "checked"
# у моделей пустое — проверка выполняется на этапе 3A.
CHECK_DATE = "2026-11-18"

SOURCES = {
    "openai": "https://developers.openai.com/api/docs/models",
    "deepseek": "https://api-docs.deepseek.com/api/list-models/",
    "qwen": "https://help.aliyun.com/en/model-studio/models",
}

PROVIDERS = ["openai", "deepseek", "qwen"]

# Порядок в списке = порядок показа (первыми — приоритетные/актуальные).
MODELS: list[dict] = [
    # ---- OpenAI (утверждённый список, строго в этом порядке) ----
    {"provider": "openai", "id": "gpt-6.2-sol", "name": "GPT-6.2 Sol", "family": "GPT-6.2",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-6.2-astra", "name": "GPT-6.2 Astra", "family": "GPT-6.2",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-6.1-terra", "name": "GPT-6.1 Terra", "family": "GPT-6.1",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-6.1-sol", "name": "GPT-6.1 Sol", "family": "GPT-6.1",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-6-astra", "name": "GPT-6 Astra", "family": "GPT-6",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-6-sol", "name": "GPT-6 Sol", "family": "GPT-6",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-6-luna", "name": "GPT-6 Luna", "family": "GPT-6",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-5.6-sol", "name": "GPT-5.6 Sol", "family": "GPT-5.6",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-5.6-terra", "name": "GPT-5.6 Terra", "family": "GPT-5.6",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},
    {"provider": "openai", "id": "gpt-5.6-luna", "name": "GPT-5.6 Luna", "family": "GPT-5.6",
     "status": "current", "source": SOURCES["openai"], "checked": "", "capabilities": []},

    # ---- DeepSeek (только подтверждённые актуальные) ----
    {"provider": "deepseek", "id": "deepseek-flash", "name": "DeepSeek V4.1 Flash", "family": "DeepSeek V4.1",
     "status": "current", "source": SOURCES["deepseek"], "checked": "", "capabilities": []},
    {"provider": "deepseek", "id": "deepseek-v4-pro", "name": "DeepSeek V4 Pro", "family": "DeepSeek V4",
     "status": "current", "source": SOURCES["deepseek"], "checked": "", "capabilities": []},

    # ---- Qwen (Alibaba Cloud Model Studio) ----
    {"provider": "qwen", "id": "qwen4-max", "name": "Qwen4 Max", "family": "Qwen4",
     "status": "current", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
    {"provider": "qwen", "id": "qwen3.8-max", "name": "Qwen3.8 Max", "family": "Qwen3.8",
     "status": "current", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
    {"provider": "qwen", "id": "qwen3.8-flash", "name": "Qwen3.8 Flash", "family": "Qwen3.8",
     "status": "current", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
    {"provider": "qwen", "id": "qwen3.7-plus", "name": "Qwen3.7 Plus", "family": "Qwen3.7",
     "status": "current", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
    # Qwen — устаревшие (совместимость с существующими агентами)
    {"provider": "qwen", "id": "qwen-max", "name": "Qwen Max", "family": "Qwen2.5",
     "status": "legacy", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
    {"provider": "qwen", "id": "qwen-plus", "name": "Qwen Plus", "family": "Qwen2.5",
     "status": "legacy", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
    {"provider": "qwen", "id": "qwen-turbo", "name": "Qwen Turbo", "family": "Qwen2.5",
     "status": "legacy", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
    {"provider": "qwen", "id": "qwen-long", "name": "Qwen Long", "family": "Qwen2.5",
     "status": "legacy", "source": SOURCES["qwen"], "checked": "", "capabilities": []},
]

# Модель по умолчанию для каждого провайдера (предлагается при выборе).
DEFAULT_MODEL: dict[str, str] = {
    "openai": "gpt-6.2-sol",
    "deepseek": "deepseek-v4-pro",
    "qwen": "qwen4-max",
}

_STATUS_ORDER = {"current": 0, "unverified": 1, "unavailable": 2, "legacy": 3}


def models_for(provider: str, include_legacy: bool = True) -> list[dict]:
    """Модели провайдера, актуальные первыми, устаревшие — в конце."""
    result = [m for m in MODELS if m["provider"] == provider]
    if not include_legacy:
        result = [m for m in result if m["status"] != "legacy"]
    result.sort(key=lambda m: _STATUS_ORDER.get(m["status"], 9))
    return result


def default_model_for(provider: str) -> str:
    return DEFAULT_MODEL.get(provider, "")


def get_model(provider: str, model_id: str) -> dict | None:
    for m in MODELS:
        if m["provider"] == provider and m["id"] == model_id:
            return m
    return None
