"""Проверка сервиса артефактов и экспорта (этап 3A.3) — без сети.

Запуск (нужны openpyxl/python-docx; есть в бандле DSH):
    python -m tests.smoke_artifacts   (из backend/)
"""
import io
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/

import app.db as db  # noqa: E402

_smoke = Path(__file__).resolve().parents[1] / "data" / "_smoke_artifacts"
if _smoke.exists():
    shutil.rmtree(_smoke, ignore_errors=True)
_smoke.mkdir(parents=True, exist_ok=True)
db.DATA_DIR = _smoke
db.DB_PATH = _smoke / "agenthub.db"

from app import repo, artifact_service  # noqa: E402

try:
    db.migrate()
    agent = repo.create_agent({"name": "T", "provider": "deepseek", "model": "deepseek-v4-pro"})
    conv = repo.create_conversation(agent["id"], "Test")

    # 1) Генерация + сохранение (TXT, stdlib).
    art = artifact_service.build_artifact(
        conv["id"], None, agent["id"], None,
        {"format": "txt", "filename": "test", "paragraphs": ["hello мир"]},
    )
    assert art["kind"] == "txt" and art["name"].endswith(".txt")
    path = db.artifacts_dir() / art["path"]
    assert path.exists() and "hello" in path.read_text(encoding="utf-8")
    assert len(repo.list_artifacts(conv["id"])) == 1
    print("build_artifact (txt) + сохранение: OK")

    # 2) «Сохранить как…» — экспорт ответа агента в DOCX.
    msg = repo.add_message(conv["id"], "agent", "Ответ агента с русским текстом", "completed")
    art2 = artifact_service.build_artifact(
        conv["id"], msg["id"], agent["id"], None,
        {"format": "docx", "filename": "response", "paragraphs": [msg["content"]]},
    )
    assert art2["kind"] == "docx"
    from docx import Document  # noqa: PLC0415

    d = Document(io.BytesIO((db.artifacts_dir() / art2["path"]).read_bytes()))
    assert "Ответ агента с русским текстом" in "\n".join(p.text for p in d.paragraphs)
    print("export message -> DOCX: OK")

    # 3) Ошибка генерации (неподдерживаемый формат) — честно возвращается.
    try:
        artifact_service.build_artifact(conv["id"], None, agent["id"], None, {"format": "exe", "filename": "x"})
        raise AssertionError("должна быть ошибка")
    except Exception as e:
        assert "Неподдерживаемый" in str(e) or "Unsupported" in str(e)
    print("неподдерживаемый формат -> ошибка: OK")

    print("SMOKE ARTIFACTS OK")
finally:
    shutil.rmtree(_smoke, ignore_errors=True)
