"""Проверка цепочки чата (этап 3A) БЕЗ сети — мок DeepSeek-адаптера.

Проверяет: сохранение пользовательского сообщения и ответа агента, сборку
контекста (system-инструкции + история), фактический usage, расчёт стоимости
с честным fallback «не рассчитано» без тарифа и расчётом при заданном тарифе.

Запуск из backend/:  .venv\\Scripts\\python.exe -m tests.smoke_chat
"""
import shutil
from pathlib import Path

import app.db as db

_smoke = Path(__file__).resolve().parents[1] / "data" / "_smoke_chat"
_smoke.mkdir(parents=True, exist_ok=True)
db.DATA_DIR = _smoke
db.DB_PATH = _smoke / "agenthub.db"

from app import repo, schemas, security  # noqa: E402
from app import api as api_module  # noqa: E402
from app import usage as usage_mod  # noqa: E402
from app.providers import deepseek  # noqa: E402

# Мок ключа и ответа DeepSeek (без сети).
security.load_key = lambda provider: "test-key" if provider == "deepseek" else None
security.has_key = lambda provider: provider == "deepseek"

CALLS = {"messages": None}


def fake_chat(api_key, model, messages, tools=None):
    CALLS["messages"] = messages
    return {
        "content": "Привет! Я агент.",
        "tool_calls": [],
        "model": model,
        "duration_ms": 123,
        "usage": {"input_tokens": 100, "output_tokens": 50, "cached_tokens": 10},
    }


deepseek.chat_completion = fake_chat

try:
    db.migrate()

    agent = repo.create_agent({
        "name": "Тест DeepSeek",
        "provider": "deepseek",
        "model": "deepseek-v4-pro",
        "system_instructions": "Отвечай кратко.",
    })
    conv = repo.create_conversation(agent["id"], "Тест")

    # 1) Без тарифа — ответ есть, стоимость «не рассчитано».
    r1 = api_module.send_message(conv["id"], schemas.MessageCreate(content="Привет"))
    assert r1.ai_available is True
    assert r1.usage is not None
    assert r1.usage.input_tokens == 100
    assert r1.usage.output_tokens == 50
    assert r1.usage.cached_tokens == 10
    assert r1.usage.duration_ms == 123
    assert r1.usage.calculated is False, "без тарифа стоимость не считается"

    msgs = repo.list_messages(conv["id"])
    assert [m["role"] for m in msgs] == ["user", "agent"], [m["role"] for m in msgs]
    assert msgs[1]["content"] == "Привет! Я агент."
    assert msgs[1]["status"] == "completed"

    # Контекст первого вызова: system-инструкция + одно user-сообщение.
    assert CALLS["messages"][0] == {"role": "system", "content": "Отвечай кратко."}
    assert CALLS["messages"][-1] == {"role": "user", "content": "Привет"}

    assert len(repo.list_usage(conv["id"])) == 1

    # 2) С тарифом — стоимость считается (без курса рубля — в исходной валюте).
    usage_mod.set_manual_tariff("deepseek-v4-pro", {
        "input": 0.28, "output": 1.68, "cache": 0.028,
        "currency": "USD", "source": "test-source",
    })
    r2 = api_module.send_message(conv["id"], schemas.MessageCreate(content="ещё раз"))
    assert r2.usage.calculated is True
    assert r2.usage.cost is not None
    assert r2.usage.currency == "USD"
    assert r2.usage.cost_rub is None, "без курса рубля — в исходной валюте"
    assert r2.usage.tariff_source == "test-source"

    # История из двух раундов передаётся как контекст.
    assert len(CALLS["messages"]) == 4, CALLS["messages"]  # system + user + assistant + user

    print("SMOKE CHAT OK")
finally:
    shutil.rmtree(_smoke, ignore_errors=True)
