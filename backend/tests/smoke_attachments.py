"""Проверка передачи содержимого вложений в модель (этап 3A.2) — без сети.

Проверяет: сохранение вложения, привязку к сообщению, и главное — что в DeepSeek
передаётся ИЗВЛЕЧЁННОЕ содержимое файла, а не только его имя.

Запуск из backend/:  .venv\\Scripts\\python.exe -m tests.smoke_attachments
"""
import shutil
from pathlib import Path

import app.db as db

_smoke = Path(__file__).resolve().parents[1] / "data" / "_smoke_att"
_smoke.mkdir(parents=True, exist_ok=True)
db.DATA_DIR = _smoke
db.DB_PATH = _smoke / "agenthub.db"

from app import repo, schemas, security  # noqa: E402
from app import api as api_module  # noqa: E402
from app.providers import deepseek  # noqa: E402

security.load_key = lambda provider: "test-key" if provider == "deepseek" else None
security.has_key = lambda provider: provider == "deepseek"

CALLS = {"messages": None}


def fake_chat(api_key, model, messages, tools=None):
    CALLS["messages"] = messages
    return {
        "content": "Понял.",
        "tool_calls": [],
        "model": model,
        "duration_ms": 10,
        "usage": {"input_tokens": 10, "output_tokens": 5, "cached_tokens": 0},
    }


deepseek.chat_completion = fake_chat

try:
    db.migrate()
    agent = repo.create_agent({"name": "T", "provider": "deepseek", "model": "deepseek-v4-pro"})
    conv = repo.create_conversation(agent["id"], "Test")

    # Имитация загрузки: файл на диск + запись в БД.
    db.attachments_dir().mkdir(parents=True, exist_ok=True)
    stored = db.new_id() + ".txt"
    content = "Секретное содержимое: E=mc^2 и 42"
    (db.attachments_dir() / stored).write_text(content, encoding="utf-8")
    att = repo.create_attachment(
        conv["id"], "note.txt", stored, len(content.encode("utf-8")), "text/plain"
    )

    # Отправка сообщения с вложением.
    r = api_module.send_message(
        conv["id"], schemas.MessageCreate(content="Что в файле?", attachment_ids=[att["id"]])
    )
    assert r.ai_available is True

    last_user = CALLS["messages"][-1]["content"]
    assert "E=mc^2" in last_user, "в модель не попало извлечённое содержимое: " + last_user
    assert "note.txt" in last_user, "не указано имя файла: " + last_user
    print("Attachment content passed to model: OK")

    # Вложение привязано к сообщению.
    msgs = repo.list_messages(conv["id"])
    user_msg = next(m for m in msgs if m["role"] == "user")
    atts = repo.list_attachments_for_message(user_msg["id"])
    assert len(atts) == 1 and atts[0]["original_name"] == "note.txt"
    print("Attachment linked to message: OK")

    # Список вложений беседы.
    assert len(repo.list_attachments(conv["id"])) == 1
    print("list_attachments: OK")

    print("SMOKE ATTACHMENTS OK")
finally:
    shutil.rmtree(_smoke, ignore_errors=True)
