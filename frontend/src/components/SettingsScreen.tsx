import { useCallback, useEffect, useState } from 'react';
import { api, getAdminToken, setAdminToken } from '../api';
import { formatDateTime } from '../format';
import type { PricingStatus, ProviderStatus, RubleRate, Tariff } from '../types';

const DEEPSEEK_MODELS = ['deepseek-v4-pro', 'deepseek-flash'];

interface Props {
  onNavigate: (s: 'workspace') => void;
  onResetLayout: () => void;
}

export default function SettingsScreen({ onNavigate, onResetLayout }: Props) {
  const [status, setStatus] = useState<ProviderStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [keyInput, setKeyInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [tariffs, setTariffs] = useState<Record<string, Tariff>>({});
  const [tariffDrafts, setTariffDrafts] = useState<Record<string, Tariff>>({});
  const [rate, setRate] = useState<RubleRate | null>(null);
  const [rateDraft, setRateDraft] = useState<RubleRate>({ rate: 0, date: '', source: '' });
  const [pricingStatus, setPricingStatus] = useState<PricingStatus | null>(null);

  // Административный токен (нужен только на публичном развёртывании Railway).
  const [adminTokenInput, setAdminTokenInput] = useState(getAdminToken());
  const [adminTokenSaved, setAdminTokenSaved] = useState(Boolean(getAdminToken()));

  const refreshStatus = useCallback(async () => {
    setStatusLoading(true);
    try {
      setStatus(await api.getDeepseekStatus());
    } catch (e) {
      setError(`Не удалось получить статус: ${e instanceof Error ? e.message : e}`);
    } finally {
      setStatusLoading(false);
    }
  }, []);

  const refreshTariffs = useCallback(async () => {
    try {
      const t = await api.getTariffs();
      setTariffs(t);
      const drafts: Record<string, Tariff> = {};
      for (const m of DEEPSEEK_MODELS) {
        drafts[m] = t[m] ?? { input: 0, output: 0, cache: 0, currency: 'USD', source: '', updated: '' };
      }
      setTariffDrafts(drafts);
    } catch {
      /* ignore */
    }
  }, []);

  const refreshRate = useCallback(async () => {
    try {
      const r = await api.getRate();
      setRate(r);
      if (r) setRateDraft(r);
    } catch {
      /* ignore */
    }
  }, []);

  const refreshPricingStatus = useCallback(async () => {
    try {
      setPricingStatus(await api.getPricingStatus());
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    refreshStatus();
    refreshTariffs();
    refreshRate();
    refreshPricingStatus();
  }, [refreshStatus, refreshTariffs, refreshRate, refreshPricingStatus]);

  const saveKey = async () => {
    const k = keyInput.trim();
    if (!k) {
      setError('Введите API-ключ.');
      return;
    }
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const st = await api.setDeepseekKey(k);
      setStatus(st);
      setKeyInput('');
      setMessage(st.connected ? 'Ключ сохранён, соединение установлено.' : 'Ключ сохранён, но соединение не установлено.');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const testConnection = async () => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      setStatus(await api.testDeepseek());
      setMessage('Проверка выполнена.');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const deleteKey = async () => {
    if (!window.confirm('Удалить сохранённый API-ключ DeepSeek?')) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      setStatus(await api.deleteDeepseekKey());
      setMessage('Ключ удалён.');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const saveAdminToken = () => {
    const t = adminTokenInput.trim();
    setAdminToken(t);
    setAdminTokenSaved(Boolean(t));
    setMessage(t ? 'Административный токен сохранён (только в этом браузере).' : 'Административный токен сброшен.');
    setError(null);
  };

  const saveTariff = async (model: string) => {
    setBusy(true);
    setError(null);
    try {
      const t = tariffDrafts[model];
      await api.setTariff(model, t);
      await refreshTariffs();
      setMessage(`Тариф для ${model} сохранён.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const saveRate = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.setRate(rateDraft);
      await refreshRate();
      setMessage('Курс рубля сохранён.');
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const setTariffField = (model: string, field: keyof Tariff, value: string) => {
    setTariffDrafts((prev) => ({
      ...prev,
      [model]: { ...prev[model], [field]: field === 'currency' || field === 'source' || field === 'updated' ? value : Number(value) },
    }));
  };

  const handleRefreshPricing = async () => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.refreshPricing();
      await refreshPricingStatus();
      if (res.ok) {
        setMessage('Тарифы обновлены с официальной страницы.');
      } else {
        setError(res.error || 'Не удалось обновить тарифы.');
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleRefreshRate = async () => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.refreshRate();
      await refreshPricingStatus();
      if (res.ok) {
        setMessage('Курс обновлён с сайта ЦБ РФ.');
      } else {
        setError(res.error || 'Не удалось обновить курс.');
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const handleRecalculate = async () => {
    if (!window.confirm('Пересчитать все исторические расчёты по текущим тарифам и курсу?')) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.recalculate();
      setMessage(`Пересчитано записей: ${res.recalculated}.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const connected = status?.connected ?? false;
  const configured = status?.configured ?? false;

  return (
    <main className="section-screen">
      <div className="section-screen-inner settings-screen">
        <div className="section-head-row">
          <h1 className="section-title">Настройки</h1>
        </div>
        <p className="section-desc">Провайдеры, ключи, тарифы и параметры интерфейса.</p>

        {message && <div className="settings-note ok">{message}</div>}
        {error && <div className="settings-note error">{error}</div>}

        {/* ---- Административный токен (публичное развёртывание) ---- */}
        <div className="settings-block">
          <div className="settings-block-title">Административный токен</div>
          <div className="field">
            <label className="field-label">Токен (X-Admin-Token)</label>
            <input
              className="field-input"
              type="password"
              value={adminTokenInput}
              onChange={(e) => setAdminTokenInput(e.target.value)}
              placeholder={adminTokenSaved ? 'Токен задан (введите новый для замены)…' : 'задаётся на Railway через AGENTHUB_ADMIN_TOKEN'}
              autoComplete="off"
            />
          </div>
          <div className="settings-actions-row">
            <button className="action-btn" onClick={saveAdminToken}>
              Сохранить токен
            </button>
          </div>
          <div className="dev-note">
            Нужен только на публичном развёртывании (Railway): защищает управление ключами, тарифами
            и удаление данных. Токен хранится в браузере и подставляется в заголовок{' '}
            <code>X-Admin-Token</code> ко всем запросам. В локальной Windows-версии не используется.
          </div>
        </div>

        {/* ---- Провайдер DeepSeek ---- */}
        <div className="settings-block">
          <div className="settings-block-title">
            Провайдеры · DeepSeek
            <StatusBadge configured={configured} connected={connected} loading={statusLoading} />
          </div>

          <div className="field">
            <label className="field-label">API-ключ (хранится вне SQLite, средствами Windows DPAPI)</label>
            <input
              className="field-input"
              type="password"
              value={keyInput}
              onChange={(e) => setKeyInput(e.target.value)}
              placeholder={configured ? 'Введите новый ключ для замены…' : 'sk-…'}
              autoComplete="off"
            />
          </div>

          <div className="settings-actions-row">
            <button className="send-btn" onClick={saveKey} disabled={busy || !keyInput.trim()}>
              {configured ? 'Заменить ключ' : 'Сохранить ключ'}
            </button>
            <button className="action-btn" onClick={testConnection} disabled={busy || !configured}>
              Проверить соединение
            </button>
            <button className="btn-danger" onClick={deleteKey} disabled={busy || !configured}>
              Удалить ключ
            </button>
          </div>

          {statusLoading && <div className="field-hint">Проверка статуса…</div>}
          {!statusLoading && status && status.error && <div className="settings-note error">{status.error}</div>}
          {!statusLoading && status && connected && status.models.length > 0 && (
            <div className="field">
              <div className="field-label">Доступные модели (по ответу API):</div>
              <div className="model-tags">
                {status.models.map((m) => (
                  <span key={m} className="model-tag">{m}</span>
                ))}
              </div>
            </div>
          )}
          <div className="dev-note">
            Ключ отправляется только на официальный адрес <code>https://api.deepseek.com</code> и не
            сохраняется в SQLite, логах или истории чатов. Проверка соединения выполняется без платной
            генерации (запрос списка моделей).
          </div>
        </div>

        {/* ---- Автообновление тарифов и курса ---- */}
        <div className="settings-block">
          <div className="settings-block-title">Автоматическое обновление тарифов и курса</div>

          <div className="settings-actions-row">
            <button className="send-btn" onClick={handleRefreshPricing} disabled={busy}>
              ⟳ Обновить тарифы DeepSeek
            </button>
            <button className="action-btn" onClick={handleRefreshRate} disabled={busy}>
              ⟳ Обновить курс USD/RUB
            </button>
            <button className="action-btn" onClick={handleRecalculate} disabled={busy}>
              ↻ Пересчитать историю
            </button>
          </div>

          <div className="status-line">
            <span className="status-label">Тарифы:</span>
            <UpdateStatus
              updatedAt={pricingStatus?.tariffs.updated_at}
              stale={pricingStatus?.tariffs.stale}
              staleError={pricingStatus?.tariffs.error}
            />
          </div>
          <div className="status-line">
            <span className="status-label">Курс:</span>
            <UpdateStatus
              updatedAt={pricingStatus?.rate.updated_at}
              stale={pricingStatus?.rate.stale}
              staleError={pricingStatus?.rate.error}
            />
            {pricingStatus?.rate.vunit_rate != null && (
              <span className="field-hint">
                {' '}{pricingStatus.rate.vunit_rate} ₽ за {pricingStatus.rate.nominal ?? 1} USD
                {pricingStatus.rate.date ? ` (на ${pricingStatus.rate.date})` : ''}
              </span>
            )}
          </div>

          <div className="dev-note">
            Тарифы загружаются с официальной страницы{' '}
            <code>api-docs.deepseek.com/quick_start/pricing</code> (вход из кэша / вход без кэша / выход,
            пик и непик UTC); курс — с <code>cbr.ru/scripts/XML_daily.asp</code>. При недоступности
            источников сохраняется последняя подтверждённая версия с пометкой «устарело». Исторические
            расчёты не пересчитываются автоматически — только кнопкой «Пересчитать историю».
          </div>
        </div>

        {/* ---- Тарифы DeepSeek ---- */}
        <div className="settings-block">
          <div className="settings-block-title">Тарифы DeepSeek (за 1 000 000 токенов)</div>
          {DEEPSEEK_MODELS.map((model) => (
            <div key={model} className="tariff-card">
              <div className="tariff-card-title">{model}</div>
              <div className="field-row">
                <div className="field">
                  <label className="field-label">Вход (input)</label>
                  <input className="field-input" type="number" step="any" min="0"
                    value={tariffDrafts[model]?.input ?? 0}
                    onChange={(e) => setTariffField(model, 'input', e.target.value)} />
                </div>
                <div className="field">
                  <label className="field-label">Выход (output)</label>
                  <input className="field-input" type="number" step="any" min="0"
                    value={tariffDrafts[model]?.output ?? 0}
                    onChange={(e) => setTariffField(model, 'output', e.target.value)} />
                </div>
                <div className="field">
                  <label className="field-label">Кэш (cache-hit)</label>
                  <input className="field-input" type="number" step="any" min="0"
                    value={tariffDrafts[model]?.cache ?? 0}
                    onChange={(e) => setTariffField(model, 'cache', e.target.value)} />
                </div>
              </div>
              <div className="field-row">
                <div className="field">
                  <label className="field-label">Валюта</label>
                  <input className="field-input" value={tariffDrafts[model]?.currency ?? 'USD'}
                    onChange={(e) => setTariffField(model, 'currency', e.target.value)} />
                </div>
                <div className="field">
                  <label className="field-label">Источник (URL/документ)</label>
                  <input className="field-input" value={tariffDrafts[model]?.source ?? ''}
                    placeholder="https://api-docs.deepseek.com/quick_start/pricing"
                    onChange={(e) => setTariffField(model, 'source', e.target.value)} />
                </div>
              </div>
              <div className="settings-actions-row">
                <button className="action-btn" onClick={() => saveTariff(model)} disabled={busy}>
                  Сохранить тариф
                </button>
                {tariffs[model] && (
                  <button className="btn-danger" onClick={async () => { await api.deleteTariff(model); await refreshTariffs(); }} disabled={busy}>
                    Удалить тариф
                  </button>
                )}
              </div>
            </div>
          ))}
          <div className="dev-note">
            Тарифы не выдумываются: указываются вручную по официальной документации с источником.
            Пока тариф не задан — стоимость показывает «не рассчитано».
          </div>
        </div>

        {/* ---- Курс рубля ---- */}
        <div className="settings-block">
          <div className="settings-block-title">Курс рубля (пересчёт)</div>
          <div className="field-row">
            <div className="field">
              <label className="field-label">Курс (₽ за 1 единицу валюты)</label>
              <input className="field-input" type="number" step="any" min="0"
                value={rateDraft.rate}
                onChange={(e) => setRateDraft((p) => ({ ...p, rate: Number(e.target.value) }))} />
            </div>
            <div className="field">
              <label className="field-label">Дата курса</label>
              <input className="field-input" value={rateDraft.date}
                placeholder="2026-11-18"
                onChange={(e) => setRateDraft((p) => ({ ...p, date: e.target.value }))} />
            </div>
            <div className="field">
              <label className="field-label">Источник (ЦБ РФ)</label>
              <input className="field-input" value={rateDraft.source}
                placeholder="cbr.ru"
                onChange={(e) => setRateDraft((p) => ({ ...p, source: e.target.value }))} />
            </div>
          </div>
          <button className="action-btn" onClick={saveRate} disabled={busy}>
            Сохранить курс
          </button>
          <div className="dev-note">
            {rate ? `Текущий курс: ${rate.rate} ₽ (${rate.date || 'без даты'}${rate.source ? ' · ' + rate.source : ''}).` : 'Курс не задан — стоимость показывается в исходной валюте.'}
          </div>
        </div>

        <div className="settings-actions">
          <button className="action-btn" onClick={onResetLayout}>
            ↺ Восстановить стандартные пропорции колонок
          </button>
          <button className="action-btn" onClick={() => onNavigate('workspace')}>
            ← Вернуться в рабочее пространство
          </button>
        </div>
      </div>
    </main>
  );
}

function StatusBadge({ configured, connected, loading }: { configured: boolean; connected: boolean; loading: boolean }) {
  if (loading) return <span className="status-badge pending">Проверка…</span>;
  if (!configured) return <span className="status-badge pending">Не настроен</span>;
  if (connected) return <span className="status-badge ok">Подключено</span>;
  return <span className="status-badge error">Ошибка подключения</span>;
}

function UpdateStatus({ updatedAt, stale, staleError }: { updatedAt?: string; stale?: boolean; staleError?: string }) {
  if (!updatedAt) {
    return <span className="status-badge pending">Не обновлялось</span>;
  }
  const label = `Обновлено: ${formatDateTime(updatedAt)}`;
  if (stale) {
    return (
      <span className="status-badge error" title={staleError || 'Последнее обновление не удалось'}>
        Устарело · {formatDateTime(updatedAt)}
      </span>
    );
  }
  return <span className="status-badge ok">{label}</span>;
}
