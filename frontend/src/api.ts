// API-клиент (обращается к backend по относительному пути /api).
// В dev-режиме Vite проксирует /api на 127.0.0.1:8000; в production
// backend раздаёт и статику, и API с одного адреса.

import type {
  Agent,
  AgentInput,
  Artifact,
  Attachment,
  Conversation,
  Message,
  ModelsResponse,
  PricingStatus,
  ProviderStatus,
  RefreshResult,
  RubleRate,
  SendResult,
  Tariff,
} from './types';

const BASE = '/api';

const ADMIN_TOKEN_KEY = 'agenthub.adminToken';

// Административный токен (для публичного развёртывания на Railway): хранится в
// localStorage и подставляется в заголовок X-Admin-Token ко всем запросам.
export function getAdminToken(): string {
  try {
    return localStorage.getItem(ADMIN_TOKEN_KEY) ?? '';
  } catch {
    return '';
  }
}

export function setAdminToken(token: string): void {
  try {
    if (token) localStorage.setItem(ADMIN_TOKEN_KEY, token);
    else localStorage.removeItem(ADMIN_TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

function authHeaders(): Record<string, string> {
  const token = getAdminToken();
  return token ? { 'X-Admin-Token': token } : {};
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    ...init,
  });
  if (!res.ok) {
    let detail = '';
    try {
      detail = (await res.json()).detail ?? '';
    } catch {
      detail = await res.text().catch(() => '');
    }
    throw new Error(`Ошибка ${res.status}${detail ? `: ${detail}` : ''}`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

async function requestForm<T>(path: string, formData: FormData): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    body: formData,
    headers: authHeaders(),
  });
  if (!res.ok) {
    let detail = '';
    try {
      detail = (await res.json()).detail ?? '';
    } catch {
      detail = await res.text().catch(() => '');
    }
    throw new Error(`Ошибка ${res.status}${detail ? `: ${detail}` : ''}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Каталог моделей
  listModels: () => request<ModelsResponse>('/models'),

  // Агенты
  listAgents: () => request<Agent[]>('/agents'),
  createAgent: (data: AgentInput) =>
    request<Agent>('/agents', { method: 'POST', body: JSON.stringify(data) }),
  updateAgent: (id: string, data: Partial<AgentInput>) =>
    request<Agent>(`/agents/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteAgent: (id: string) =>
    request<void>(`/agents/${id}`, { method: 'DELETE' }),

  // Беседы
  listConversations: (agentId?: string) =>
    request<Conversation[]>(
      `/conversations${agentId ? `?agent_id=${encodeURIComponent(agentId)}` : ''}`,
    ),
  createConversation: (agentId: string, title?: string) =>
    request<Conversation>('/conversations', {
      method: 'POST',
      body: JSON.stringify({ agent_id: agentId, title: title ?? '' }),
    }),
  listMessages: (conversationId: string) =>
    request<Message[]>(`/conversations/${conversationId}/messages`),
  sendMessage: (conversationId: string, content: string, attachmentIds?: string[]) =>
    request<SendResult>(`/conversations/${conversationId}/messages`, {
      method: 'POST',
      body: JSON.stringify({ content, attachment_ids: attachmentIds ?? [] }),
    }),

  // Вложения (этап 3A.2)
  uploadAttachments: (conversationId: string, files: File[]) => {
    const fd = new FormData();
    fd.append('conversation_id', conversationId);
    for (const f of files) fd.append('files', f, f.name);
    return requestForm<Attachment[]>('/attachments', fd);
  },
  listAttachments: (conversationId: string) =>
    request<Attachment[]>(`/conversations/${conversationId}/attachments`),
  deleteAttachment: (id: string) =>
    request<void>(`/attachments/${id}`, { method: 'DELETE' }),
  attachmentUrl: (id: string) => `${BASE}/attachments/${id}`,

  // Артефакты (сформированные файлы, этап 3A.3)
  listArtifacts: (conversationId: string) =>
    request<Artifact[]>(`/conversations/${conversationId}/artifacts`),
  exportMessage: (conversationId: string, messageId: string, format: string) =>
    request<Artifact>(`/conversations/${conversationId}/export`, {
      method: 'POST',
      body: JSON.stringify({ message_id: messageId, format }),
    }),
  deleteArtifact: (id: string) =>
    request<void>(`/artifacts/${id}`, { method: 'DELETE' }),
  artifactUrl: (id: string) => `${BASE}/artifacts/${id}`,

  // Провайдер DeepSeek (этап 3A)
  getDeepseekStatus: () => request<ProviderStatus>('/providers/deepseek/status'),
  setDeepseekKey: (api_key: string) =>
    request<ProviderStatus>('/providers/deepseek/key', {
      method: 'POST',
      body: JSON.stringify({ api_key }),
    }),
  testDeepseek: () =>
    request<ProviderStatus>('/providers/deepseek/test', { method: 'POST' }),
  deleteDeepseekKey: () =>
    request<ProviderStatus>('/providers/deepseek/key', { method: 'DELETE' }),

  // Тарифы и курс рубля (для расчёта стоимости)
  getTariffs: () => request<Record<string, Tariff>>('/settings/tariffs'),
  setTariff: (model: string, tariff: Tariff) =>
    request<Record<string, Tariff>>('/settings/tariffs', {
      method: 'PUT',
      body: JSON.stringify({ model, ...tariff }),
    }),
  deleteTariff: (model: string) =>
    request<Record<string, Tariff>>(`/settings/tariffs/${encodeURIComponent(model)}`, {
      method: 'DELETE',
    }),
  getRate: () => request<RubleRate | null>('/settings/rate'),
  setRate: (rate: RubleRate) =>
    request<RubleRate>('/settings/rate', {
      method: 'PUT',
      body: JSON.stringify(rate),
    }),

  // Авто-обновление тарифов/курса (этап 3A.1)
  getPricingStatus: () => request<PricingStatus>('/settings/pricing-status'),
  refreshPricing: () => request<RefreshResult>('/settings/refresh-pricing', { method: 'POST' }),
  refreshRate: () => request<RefreshResult>('/settings/refresh-rate', { method: 'POST' }),
  recalculate: () => request<{ recalculated: number }>('/settings/recalculate', { method: 'POST' }),
};
