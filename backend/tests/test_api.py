"""Базовые тесты API (pytest + httpx через TestClient).

Запуск (из backend/):
    python -m pytest -q
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Изолированная БД в temp-каталоге.
    monkeypatch.setattr("app.db.DATA_DIR", tmp_path)
    monkeypatch.setattr("app.db.DB_PATH", tmp_path / "test.db")

    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_seed_agents(client):
    r = client.get("/api/agents")
    assert r.status_code == 200
    agents = r.json()
    assert len(agents) >= 1
    assert all("id" in a and "name" in a for a in agents)


def test_agent_crud(client):
    r = client.post(
        "/api/agents",
        json={"name": "Тестовый агент", "purpose": "Проверка", "provider": "deepseek"},
    )
    assert r.status_code == 201
    agent = r.json()
    agent_id = agent["id"]

    # Обновление
    r = client.put(f"/api/agents/{agent_id}", json={"name": "Переименован"})
    assert r.status_code == 200
    assert r.json()["name"] == "Переименован"

    # Удаление
    r = client.delete(f"/api/agents/{agent_id}")
    assert r.status_code == 204

    r = client.get(f"/api/agents/{agent_id}")
    assert r.status_code == 404


def test_conversation_and_message(client):
    agents = client.get("/api/agents").json()
    agent_id = agents[0]["id"]

    r = client.post("/api/conversations", json={"agent_id": agent_id, "title": "Тест"})
    assert r.status_code == 201
    conv = r.json()
    conv_id = conv["id"]

    # Отправка сообщения без ИИ
    r = client.post(f"/api/conversations/{conv_id}/messages", json={"content": "Привет"})
    assert r.status_code == 200
    body = r.json()
    assert body["ai_available"] is False
    assert body["message"]["role"] == "user"

    # Сообщение сохранено
    r = client.get(f"/api/conversations/{conv_id}/messages")
    assert r.status_code == 200
    assert len(r.json()) == 1
