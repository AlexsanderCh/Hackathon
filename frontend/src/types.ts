// Общие типы интерфейса и API.

export type MessageRole = 'user' | 'agent' | 'system';
export type RunStatus = 'working' | 'completed' | 'error' | 'stopped';

// Разделы верхней навигации.
export type SectionId =
  | 'workspace'
  | 'agents'
  | 'tasks'
  | 'tools'
  | 'analytics'
  | 'settings';

// ---------- Агенты ----------

export interface Agent {
  id: string;
  name: string;
  purpose: string;
  system_instructions: string;
  provider: string;
  model: string;
  allowed_tools: string[];
  max_steps: number;
  time_limit_s: number;
  token_limit: number;
  is_template: boolean;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface AgentInput {
  name: string;
  purpose: string;
  system_instructions: string;
  provider: string;
  model: string;
}

// Каталог моделей (ответ GET /api/models).
export type ModelStatus = 'current' | 'legacy' | 'unavailable' | 'unverified';

export interface ModelInfo {
  provider: string;
  /** Точный API-идентификатор модели. */
  id: string;
  /** Отображаемое имя модели. */
  name: string;
  family: string;
  status: ModelStatus;
  source: string;
  checked: string;
  capabilities: string[];
}

export interface ModelsResponse {
  providers: string[];
  models: ModelInfo[];
  defaults: Record<string, string>;
  updated_at?: string;
}

// ---------- Беседы и сообщения ----------

export interface Conversation {
  id: string;
  agent_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: MessageRole;
  content: string;
  status: string;
  created_at: string;
  attachments: Attachment[];
}

export interface Attachment {
  id: string;
  conversation_id: string | null;
  message_id: string | null;
  original_name: string;
  size_bytes: number;
  mime_type: string;
  kind: string;
  created_at: string;
}

export interface SendResult {
  message: Message;
  ai_available: boolean;
  note: string;
  usage?: Usage | null;
  artifacts: Artifact[];
  /** true — ответ сгенерирован в демонстрационном режиме (без обращения к API). */
  demo?: boolean;
}

export interface Artifact {
  id: string;
  conversation_id: string | null;
  message_id: string | null;
  agent_id: string | null;
  task_run_id: string | null;
  name: string;
  size_bytes: number;
  kind: string;
  created_at: string;
}

// Фактический usage из ответа провайдера + расчёт стоимости (снапшот).
export interface Usage {
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number;
  duration_ms: number;
  calculated: boolean;
  peak: boolean | null;
  currency: string | null;
  cost: number | null;
  cost_rub: number | null;
  tariff_input_miss: number | null;
  tariff_input_hit: number | null;
  tariff_output: number | null;
  tariff_source: string;
  tariff_date: string;
  rate_rub: number | null;
  rate_nominal: number | null;
  rate_date: string;
  rate_source: string;
}

// Статус авто-обновления тарифов и курса.
export interface PricingStatus {
  tariffs: {
    updated_at: string;
    stale: boolean;
    error: string;
    source: string;
  };
  rate: {
    updated_at: string;
    stale: boolean;
    error: string;
    source: string;
    date: string;
    nominal: number | null;
    vunit_rate: number | null;
  };
}

// Результат ручного обновления тарифов/курса.
export interface RefreshResult {
  ok: boolean;
  error: string;
  updated_at: string;
  stale: boolean;
}

// ---------- Провайдеры / настройки ----------

export interface ProviderStatus {
  provider: string;
  configured: boolean;
  connected: boolean;
  models: string[];
  error: string;
}

// Тариф модели: ставка за 1 000 000 токенов (input/output/cache).
export interface Tariff {
  input: number;
  output: number;
  cache: number;
  currency: string;
  source: string;
  updated: string;
}

export interface RubleRate {
  rate: number;
  date: string;
  source: string;
}

// ---------- Представление ----------

export interface Metric {
  label: string;
  value: string;
  unit: string;
  /** true — значение демонстрационное, не реальный расход API. */
  demo?: boolean;
}

export interface WorkStep {
  id: string;
  label: string;
  detail: string;
  time: string;
  state: 'done' | 'running' | 'error';
}

export interface UsageRow {
  provider: string;
  model: string;
  inputTokens: number;
  outputTokens: number;
  cost: string;
  currency: string;
}
