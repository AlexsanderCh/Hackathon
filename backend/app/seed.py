"""Начальные данные (шаблоны агентов) при первом запуске.

Это предустановленные ШАБЛОНЫ (is_template=1), а не подключённые интеграции.
Никаких реальных подключений/ключей здесь нет.
"""
from __future__ import annotations

from . import repo

TEMPLATES = [
    {
        "name": "Финансовый аналитик",
        "purpose": "Анализ финансовых данных, себестоимости и отчётность",
        "provider": "deepseek",
        "model": "deepseek-v4-pro",
    },
    {
        "name": "Аудитор",
        "purpose": "Проверка отчётности и контроль показателей",
        "provider": "qwen",
        "model": "qwen4-max",
    },
    {
        "name": "Агент закупок",
        "purpose": "Сравнение предложений и анализ закупок",
        "provider": "openai",
        "model": "gpt-6.2-astra",
    },
    {
        "name": "Почтовый агент",
        "purpose": "Разбор и классификация входящих писем",
        "provider": "deepseek",
        "model": "deepseek-v4-pro",
    },
    {
        "name": "Агент обучения",
        "purpose": "Помощь в освоении материалов и проверке знаний",
        "provider": "qwen",
        "model": "qwen4-max",
    },
]


def seed_if_empty() -> None:
    """Создать шаблоны агентов, если таблица пуста."""
    if repo.list_agents():
        return
    for t in TEMPLATES:
        data = dict(t)
        data["system_instructions"] = (
            "Ты — ИИ-агент платформы AI AgentHub. Отвечай на русском языке. "
            "Используй только разрешённые инструменты."
        )
        agent = repo.create_agent(data)
        # Пометить как шаблон (repo.create_agent всегда ставит is_template=0).
        _mark_template(agent["id"])


def _mark_template(agent_id: str) -> None:
    from . import db

    conn = db.get_conn()
    try:
        conn.execute("UPDATE agents SET is_template = 1 WHERE id = ?", (agent_id,))
        conn.commit()
    finally:
        conn.close()
