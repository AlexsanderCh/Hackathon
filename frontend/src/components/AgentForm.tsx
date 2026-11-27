import { useEffect, useState } from 'react';
import { api } from '../api';
import type { Agent, AgentInput, ModelInfo } from '../types';

const PROVIDERS = [
  { value: '', label: 'Не выбран' },
  { value: 'openai', label: 'OpenAI' },
  { value: 'deepseek', label: 'DeepSeek' },
  { value: 'qwen', label: 'Qwen' },
];

// Локальный fallback-каталог (актуальные модели), если /api/models недоступен.
const FALLBACK_MODELS: ModelInfo[] = [
  { provider: 'openai', id: 'gpt-6.2-sol', name: 'GPT-6.2 Sol', family: 'GPT-6.2', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-6.2-astra', name: 'GPT-6.2 Astra', family: 'GPT-6.2', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-6.1-terra', name: 'GPT-6.1 Terra', family: 'GPT-6.1', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-6.1-sol', name: 'GPT-6.1 Sol', family: 'GPT-6.1', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-6-astra', name: 'GPT-6 Astra', family: 'GPT-6', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-6-sol', name: 'GPT-6 Sol', family: 'GPT-6', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-6-luna', name: 'GPT-6 Luna', family: 'GPT-6', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-5.6-sol', name: 'GPT-5.6 Sol', family: 'GPT-5.6', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-5.6-terra', name: 'GPT-5.6 Terra', family: 'GPT-5.6', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'openai', id: 'gpt-5.6-luna', name: 'GPT-5.6 Luna', family: 'GPT-5.6', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'deepseek', id: 'deepseek-flash', name: 'DeepSeek V4.1 Flash', family: 'DeepSeek V4.1', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'deepseek', id: 'deepseek-v4-pro', name: 'DeepSeek V4 Pro', family: 'DeepSeek V4', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'qwen', id: 'qwen4-max', name: 'Qwen4 Max', family: 'Qwen4', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'qwen', id: 'qwen3.8-max', name: 'Qwen3.8 Max', family: 'Qwen3.8', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'qwen', id: 'qwen3.8-flash', name: 'Qwen3.8 Flash', family: 'Qwen3.8', status: 'current', source: '', checked: '', capabilities: [] },
  { provider: 'qwen', id: 'qwen3.7-plus', name: 'Qwen3.7 Plus', family: 'Qwen3.7', status: 'current', source: '', checked: '', capabilities: [] },
];
const FALLBACK_DEFAULTS: Record<string, string> = {
  openai: 'gpt-6.2-sol',
  deepseek: 'deepseek-v4-pro',
  qwen: 'qwen4-max',
};

interface Props {
  agent: Agent | null;
  onClose: () => void;
  onSave: (data: AgentInput, editingId: string | null) => void;
}

export default function AgentForm({ agent, onClose, onSave }: Props) {
  const [name, setName] = useState(agent?.name ?? '');
  const [purpose, setPurpose] = useState(agent?.purpose ?? '');
  const [systemInstructions, setSystemInstructions] = useState(
    agent?.system_instructions ?? '',
  );
  const [provider, setProvider] = useState(agent?.provider ?? '');
  const [model, setModel] = useState(agent?.model ?? '');
  const [models, setModels] = useState<ModelInfo[]>(FALLBACK_MODELS);
  const [defaults, setDefaults] = useState<Record<string, string>>(FALLBACK_DEFAULTS);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listModels()
      .then((res) => {
        if (res && res.models && res.models.length) setModels(res.models);
        if (res && res.defaults) setDefaults(res.defaults);
      })
      .catch(() => {
        /* остаёмся на fallback-каталоге */
      });
  }, []);

  const providerModels = models.filter((m) => m.provider === provider);
  const currentModels = providerModels.filter((m) => m.status !== 'legacy');
  // Устаревшие модели не показываем ни при создании, ни при редактировании.
  const knownIds = currentModels.map((m) => m.id);
  const modelIsKnown = model === '' || knownIds.includes(model);
  const selectedInfo = models.find((m) => m.provider === provider && m.id === model);
  const isLegacySelected = selectedInfo?.status === 'legacy';

  const handleProviderChange = (p: string) => {
    setProvider(p);
    // Проверка совместимости: если выбранная модель не относится к новому
    // провайдеру (или устаревшая) — предложить актуальную модель по умолчанию.
    const ids = models.filter((m) => m.provider === p && m.status !== 'legacy').map((m) => m.id);
    if (!ids.includes(model)) {
      setModel(defaults[p] ?? ids[0] ?? '');
    }
  };

  const submit = () => {
    if (!name.trim()) {
      setError('Укажите название агента.');
      return;
    }
    const data: AgentInput = {
      name: name.trim(),
      purpose: purpose.trim(),
      system_instructions: systemInstructions,
      provider,
      model,
    };
    onSave(data, agent?.id ?? null);
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box modal-box-sm" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title">{agent ? 'Изменение агента' : 'Новый агент'}</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        <div className="modal-body">
          <div className="field">
            <label className="field-label">Название агента *</label>
            <input
              className="field-input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Например: Финансовый аналитик"
            />
          </div>

          <div className="field">
            <label className="field-label">Назначение агента</label>
            <input
              className="field-input"
              value={purpose}
              onChange={(e) => setPurpose(e.target.value)}
              placeholder="Краткое описание задач агента"
            />
          </div>

          <div className="field">
            <label className="field-label">Системные инструкции</label>
            <textarea
              className="field-input textarea"
              value={systemInstructions}
              onChange={(e) => setSystemInstructions(e.target.value)}
              placeholder="Инструкции, определяющие поведение агента"
              rows={3}
            />
          </div>

          <div className="field">
            <label className="field-label">Провайдер ИИ</label>
            <select
              className="field-input"
              value={provider}
              onChange={(e) => handleProviderChange(e.target.value)}
            >
              {PROVIDERS.map((p) => (
                <option key={p.value} value={p.value}>
                  {p.label}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label className="field-label">Модель ИИ</label>
            <select
              className="field-input"
              value={modelIsKnown ? model : ''}
              onChange={(e) => setModel(e.target.value)}
              disabled={!provider}
            >
              <option value="">
                {provider ? (model ? 'Выберите модель' : 'Модель не выбрана') : 'Сначала выберите провайдера'}
              </option>
              <optgroup label="Актуальные">
                {currentModels.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                  </option>
                ))}
              </optgroup>
            </select>
            {provider && !model && (
              <div className="field-hint">Модель не выбрана — выберите из списка.</div>
            )}
            {!modelIsKnown && model && !isLegacySelected && (
              <div className="field-hint legacy-warn">
                Модель «{model}» недоступна в каталоге — выберите актуальную замену.
              </div>
            )}
            {isLegacySelected && (
              <div className="field-hint legacy-warn">
                Модель устаревшая — рекомендуется выбрать актуальную замену.
              </div>
            )}
          </div>

          {error && <div className="form-error">{error}</div>}
        </div>

        <div className="modal-footer">
          <button className="action-btn" onClick={onClose}>Отмена</button>
          <button className="send-btn" onClick={submit}>
            {agent ? 'Сохранить' : 'Создать'}
          </button>
        </div>
      </div>
    </div>
  );
}
