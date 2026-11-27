"""Сервис создания и сохранения артефактов (сформированных файлов, этап 3A.3).

ИИ-модель готовит спецификацию документа, а этот сервис создаёт физический файл,
сохраняет его в `backend/data/artifacts` и регистрирует в таблице `artifacts`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import db
from . import repo
from .tools import exports

# Определение инструмента create_file для function calling (OpenAI-совместимый формат).
CREATE_FILE_TOOL = {
    "type": "function",
    "function": {
        "name": "create_file",
        "description": (
            "Создать файл с заданным содержимым. Форматы: docx, xlsx, pdf, pptx, csv, "
            "txt, md, json, html, zip. Содержимое передаётся структурированно: title "
            "(заголовок), paragraphs (абзацы), sections (разделы с heading/paragraphs/table), "
            "table (headers+rows), slides (title+bullets)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "format": {
                    "type": "string",
                    "enum": list(exports.FORMATS),
                    "description": "Формат файла",
                },
                "filename": {"type": "string", "description": "Имя файла без расширения"},
                "title": {"type": "string", "description": "Заголовок документа"},
                "paragraphs": {"type": "array", "items": {"type": "string"}},
                "sections": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "heading": {"type": "string"},
                            "paragraphs": {"type": "array", "items": {"type": "string"}},
                            "table": {
                                "type": "object",
                                "properties": {
                                    "headers": {"type": "array", "items": {"type": "string"}},
                                    "rows": {"type": "array", "items": {"type": "array"}},
                                },
                            },
                        },
                    },
                },
                "table": {
                    "type": "object",
                    "properties": {
                        "headers": {"type": "array", "items": {"type": "string"}},
                        "rows": {"type": "array", "items": {"type": "array"}},
                    },
                },
                "slides": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "bullets": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
                "data": {"description": "Произвольные данные для JSON"},
                "files": {"type": "object", "description": "Словарь имя→содержимое для ZIP"},
            },
            "required": ["format", "filename"],
        },
    },
}


def _unique_stored_name(filename: str) -> str:
    ext = re.sub(r"[^a-z0-9.]", "", Path(filename).suffix.lower())[:12]
    return db.new_id() + ext


def build_artifact(
    conversation_id: str | None,
    message_id: str | None,
    agent_id: str | None,
    task_run_id: str | None,
    spec: dict,
) -> dict:
    """Сгенерировать файл, сохранить и зарегистрировать. Возвращает запись артефакта."""
    filename, data = exports.generate(spec)
    kind = (spec.get("format") or "").strip().lower()
    stored_name = _unique_stored_name(filename)
    db.artifacts_dir().mkdir(parents=True, exist_ok=True)
    (db.artifacts_dir() / stored_name).write_bytes(data)
    return repo.create_artifact(
        conversation_id=conversation_id,
        message_id=message_id,
        agent_id=agent_id,
        task_run_id=task_run_id,
        name=filename,
        stored_name=stored_name,
        size_bytes=len(data),
        kind=kind,
    )


def execute_create_file(
    conversation_id: str | None,
    message_id: str | None,
    agent_id: str | None,
    task_run_id: str | None,
    arguments: str | dict,
) -> dict:
    """Выполнить вызов инструмента create_file.

    `arguments` — строка JSON или dict (спецификация документа).
    Возвращает результат для tool-ответа: {"ok": bool, "name": str, "size": int, "error": str}.
    """
    if isinstance(arguments, str):
        try:
            spec = json.loads(arguments)
        except json.JSONDecodeError as e:
            return {"ok": False, "name": "", "size": 0, "error": f"неверные аргументы JSON: {e}"}
    else:
        spec = arguments

    if not isinstance(spec, dict):
        return {"ok": False, "name": "", "size": 0, "error": "аргументы должны быть объектом"}

    try:
        art = build_artifact(conversation_id, message_id, agent_id, task_run_id, spec)
    except Exception as e:  # noqa: BLE001 — ошибку генерации возвращаем модели
        return {"ok": False, "name": "", "size": 0, "error": str(e)}

    return {"ok": True, "name": art["name"], "size": art["size_bytes"], "error": ""}
