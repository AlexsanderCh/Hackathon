"""Pydantic-схемы запросов/ответов API.

Поля формы агента (создание/изменение) — только 5 пользовательских:
name, purpose, system_instructions, provider, model.
Технические лимиты (allowed_tools, max_steps, time_limit_s, token_limit)
задаются внутренними значениями и НЕ редактируются пользователем.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

# ---------- Агенты ----------


class AgentBase(BaseModel):
    name: str
    purpose: str = ""
    system_instructions: str = ""
    provider: str = ""
    model: str = ""


class AgentCreate(AgentBase):
    pass


class AgentUpdate(BaseModel):
    name: str | None = None
    purpose: str | None = None
    system_instructions: str | None = None
    provider: str | None = None
    model: str | None = None
    status: str | None = None


class Agent(AgentBase):
    id: str
    # Внутренние/технические поля (не редактируются в форме).
    allowed_tools: list[str] = Field(default_factory=list)
    max_steps: int = 0
    time_limit_s: int = 0
    token_limit: int = 0
    is_template: bool = False
    status: str = "active"
    created_at: str
    updated_at: str


# ---------- Беседы и сообщения ----------


class ConversationCreate(BaseModel):
    agent_id: str
    title: str = ""


class Conversation(BaseModel):
    id: str
    agent_id: str
    title: str
    created_at: str
    updated_at: str


class MessageCreate(BaseModel):
    content: str
    attachment_ids: list[str] = Field(default_factory=list)


class Attachment(BaseModel):
    id: str
    conversation_id: str | None = None
    message_id: str | None = None
    original_name: str
    size_bytes: int = 0
    mime_type: str = ""
    kind: str = "in"
    created_at: str = ""


class Message(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    status: str
    created_at: str
    attachments: list[Attachment] = Field(default_factory=list)


class Usage(BaseModel):
    """Фактический usage + расчёт стоимости (снапшот тарифа/курса)."""
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    duration_ms: int = 0
    calculated: bool = False
    peak: bool | None = None
    currency: str | None = None
    cost: float | None = None
    cost_rub: float | None = None
    tariff_input_miss: float | None = None
    tariff_input_hit: float | None = None
    tariff_output: float | None = None
    tariff_source: str = ""
    tariff_date: str = ""
    rate_rub: float | None = None
    rate_nominal: int | None = None
    rate_date: str = ""
    rate_source: str = ""


class SendResult(BaseModel):
    message: Message
    ai_available: bool
    note: str
    usage: Usage | None = None
    artifacts: list[Artifact] = Field(default_factory=list)
    # true — ответ сгенерирован в демонстрационном режиме (без обращения к API).
    demo: bool = False


# ---------- Артефакты (сформированные файлы) ----------


class Artifact(BaseModel):
    id: str
    conversation_id: str | None = None
    message_id: str | None = None
    agent_id: str | None = None
    task_run_id: str | None = None
    name: str
    size_bytes: int = 0
    kind: str = ""
    created_at: str = ""


class ExportPayload(BaseModel):
    message_id: str
    format: str = "docx"


# ---------- Провайдеры ----------


class ProviderKeyPayload(BaseModel):
    api_key: str


class ProviderStatus(BaseModel):
    provider: str
    configured: bool
    connected: bool = False
    models: list[str] = []
    error: str = ""


class TariffPayload(BaseModel):
    model: str
    input: float
    output: float
    cache: float = 0.0
    currency: str = "USD"
    source: str = ""
    updated: str = ""


class RatePayload(BaseModel):
    rate: float
    date: str = ""
    source: str = ""


# ---------- Настройки ----------


class SettingsPayload(BaseModel):
    values: dict[str, str] = Field(default_factory=dict)
