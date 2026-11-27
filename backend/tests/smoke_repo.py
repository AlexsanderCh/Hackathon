"""Проверка уровня данных (только stdlib: sqlite3) — без FastAPI.

Запуск из backend/:  py -3.14 -m tests.smoke_repo
"""
import shutil
from pathlib import Path

import app.db as db

# Изолированная БД в обычном каталоге внутри workspace (tempfile.mkdtemp
# создаёт каталоги с ограниченными ACL, которые песочница блокирует).
_smoke = Path(__file__).resolve().parents[1] / "data" / "_smoke"
_smoke.mkdir(parents=True, exist_ok=True)
db.DATA_DIR = _smoke
db.DB_PATH = _smoke / "agenthub.db"

from app import repo, seed  # noqa: E402

try:
    db.migrate()
    seed.seed_if_empty()

    agents = repo.list_agents()
    assert len(agents) >= 1, "нет предустановленных агентов"
    for a in agents:
        # Регрессия: allowed_tools должен быть list, is_template — bool.
        assert isinstance(a["allowed_tools"], list), "allowed_tools не list"
        assert isinstance(a["is_template"], bool), "is_template не bool"
    print("Агенты (шаблоны):", [a["name"] for a in agents])

    # CRUD агента
    a = repo.create_agent({"name": "Тест", "purpose": "Проверка", "provider": "deepseek"})
    assert a and a["name"] == "Тест"
    a = repo.update_agent(a["id"], {"name": "Переименован"})
    assert a["name"] == "Переименован"
    assert repo.delete_agent(a["id"]) is True
    assert repo.get_agent(a["id"]) is None
    print("CRUD агента: OK")

    # Беседа + сообщение
    agent_id = agents[0]["id"]
    c = repo.create_conversation(agent_id, "Тестовый чат")
    assert c["agent_id"] == agent_id
    m = repo.add_message(c["id"], "user", "Привет")
    assert m["role"] == "user"
    assert len(repo.list_messages(c["id"])) == 1
    print("Беседа + сообщение: OK")

    # Настройки
    repo.put_settings({"a": "1"})
    assert repo.get_settings()["a"] == "1"
    print("Настройки: OK")

    print("SMOKE OK")
finally:
    shutil.rmtree(_smoke, ignore_errors=True)
