"""Проверка цикла вызова инструмента create_file (этап 3A.3) — без сети.

Запуск из backend/:  .venv\\Scripts\\python.exe -m tests.smoke_toolcall
"""
import shutil
import sys
from pathlib import Path

import app.db as db

_smoke = Path(__file__).resolve().parents[1] / "data" / "_smoke_toolcall"
_smoke.mkdir(parents=True, exist_ok=True)
db.DATA_DIR = _smoke
db.DB_PATH = _smoke / "agenthub.db"

from app import repo, schemas, security  # noqa: E402
from app import api as api_module  # noqa: E402
from app.providers import deepseek  # noqa: E402

security.load_key = lambda provider: "test-key" if provider == "deepseek" else None
security.has_key = lambda provider: provider == "deepseek"

CALLS = []


def fake_chat(api_key, model, messages, tools=None):
    CALLS.append(messages)
    if len(CALLS) == 1:
        # Первый вызов — модель просит создать файл.
        return {
            "content": "",
            "tool_calls": [{
                "id": "call_1",
                "type": "function",
                "function": {
                    "name": "create_file",
                    "arguments": '{"format":"txt","filename":"result","paragraphs":["привет мир"]}',
                },
            }],
            "model": model,
            "duration_ms": 10,
            "usage": {"input_tokens": 10, "output_tokens": 5, "cached_tokens": 0},
        }
    # Второй вызов — финальный ответ после выполнения инструмента.
    return {
        "content": "Файл создан: result.txt",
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

    r = api_module.send_message(conv["id"], schemas.MessageCreate(content="Сохрани в txt"))
    assert r.ai_available is True
    assert len(r.artifacts) == 1, r.artifacts
    assert r.artifacts[0].kind == "txt"
    assert r.message.content == "Файл создан: result.txt"

    # Файл привязан к ответу агента и существует на диске.
    art_row = repo.list_artifacts(conv["id"])[0]
    assert art_row["message_id"] == r.message.id
    assert (db.artifacts_dir() / art_row["path"]).exists()
    assert "привет мир" in (db.artifacts_dir() / art_row["path"]).read_text(encoding="utf-8")

    print("tool loop -> create_file: OK")
    print("SMOKE TOOLCALL OK")
finally:
    shutil.rmtree(_smoke, ignore_errors=True)
