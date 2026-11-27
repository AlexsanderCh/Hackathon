"""Проверка переносимости Linux/Railway без сети и без внешних сервисов.

Проверяет: конфигурацию из окружения, ключ DeepSeek из переменной окружения,
демонстрационный режим (ответ без ключа), защиту административных функций,
лимит месячного бюджета и поиск шрифта с кириллицей.

Запуск из backend/:  .venv\\Scripts\\python.exe -m tests.smoke_deploy
"""
import os
import shutil
from pathlib import Path

import app.db as db

_tmp = Path(__file__).resolve().parents[1] / "data" / "_smoke_deploy"
_tmp.mkdir(parents=True, exist_ok=True)
db.DATA_DIR = _tmp
db.DB_PATH = _tmp / "agenthub.db"

from fastapi import HTTPException  # noqa: E402
from app import api as api_module  # noqa: E402
from app import config, gate, repo, schemas, security  # noqa: E402


def main() -> None:
    db.migrate()

    # --- config: флаги и лимиты ---
    os.environ["AGENTHUB_DEMO_MODE"] = "1"
    assert config.demo_mode() is True
    os.environ.pop("AGENTHUB_DEMO_MODE", None)
    assert config.demo_mode() is False
    assert config.admin_token() is None
    assert config.public_mode() is False
    assert config.rate_limit_per_min() == 0  # локальный режим — без лимита
    assert config.max_monthly_cost_usd() is None

    # --- security: ключ из переменной окружения ---
    os.environ["DEEPSEEK_API_KEY"] = "sk-env-test"
    assert security.has_key("deepseek") is True
    assert security.load_key("deepseek") == "sk-env-test"
    # env-ключ имеет приоритет и не зависит от файлового DPAPI-хранилища.
    assert security._env_key("deepseek") == "sk-env-test"
    os.environ.pop("DEEPSEEK_API_KEY", None)
    assert security._env_key("deepseek") is None

    # --- демо-режим: ответ без ключа, отчётливо помечен ---
    orig_load, orig_has = security.load_key, security.has_key
    security.load_key = lambda p: None
    security.has_key = lambda p: False

    os.environ["AGENTHUB_DEMO_MODE"] = "1"
    agent = repo.create_agent({"name": "Демо", "provider": "deepseek", "model": "deepseek-v4-pro"})
    conv = repo.create_conversation(agent["id"], "demo")
    r = api_module.send_message(conv["id"], schemas.MessageCreate(content="привет"))
    assert r.demo is True
    assert r.ai_available is True
    assert "Демонстрационный режим" in r.message.content

    # Без демо-режима и без ключа — честное «ключ не настроен».
    os.environ.pop("AGENTHUB_DEMO_MODE", None)
    r2 = api_module.send_message(conv["id"], schemas.MessageCreate(content="ещё"))
    assert r2.demo is False
    assert r2.ai_available is False

    security.load_key, security.has_key = orig_load, orig_has

    # --- gate: защита административных функций ---
    os.environ["AGENTHUB_ADMIN_TOKEN"] = "secret-token"
    try:
        gate.require_admin(None, None)
        raise AssertionError("require_admin должен был отказать без токена")
    except HTTPException as e:
        assert e.status_code == 401
    gate.require_admin("secret-token", None)  # заголовок X-Admin-Token
    gate.require_admin(None, "Bearer secret-token")  # заголовок Authorization
    os.environ.pop("AGENTHUB_ADMIN_TOKEN", None)

    # --- gate: месячный бюджет расходов ---
    os.environ["AGENTHUB_MAX_MONTHLY_COST_USD"] = "0.01"
    gate.enforce_spend_cap()  # расходов ещё нет — проходит
    run = repo.create_task_run(conv["id"], agent["id"], "deepseek", "deepseek-v4-pro")
    repo.add_usage(run["id"], "deepseek", "deepseek-v4-pro", 1_000_000, 1_000_000, 0,
                   {"cost": 5.0, "currency": "USD"})
    try:
        gate.enforce_spend_cap()
        raise AssertionError("enforce_spend_cap должен был заблокировать вызов")
    except HTTPException as e:
        assert e.status_code == 429
    os.environ.pop("AGENTHUB_MAX_MONTHLY_COST_USD", None)

    # --- шрифт с кириллицей: функция возвращает существующий путь ---
    from app.tools import exports  # noqa: PLC0415

    try:
        font = exports._find_cyrillic_font()
        assert Path(font).exists()
    except exports.ExportError:
        pass  # допустимо на машине без подходящего шрифта

    print("SMOKE DEPLOY OK")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(_tmp, ignore_errors=True)
