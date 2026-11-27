import type { ReactNode } from 'react';
import type { Agent, Usage } from '../types';
import { demoCost } from '../demo/demoData';

interface Props {
  agent: Agent | null;
  usage: Usage | null;
  onClose: () => void;
}

export default function CostModal({ agent, usage, onClose }: Props) {
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box modal-box-md" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <span className="modal-title">Детализация стоимости</span>
          <button className="modal-close" onClick={onClose}>✕</button>
        </div>

        <div className="modal-body">
          <div className="cost-section-title">Реальный расчёт — текущее задание</div>
          {usage ? (
            <RealBreakdown usage={usage} model={agent?.model ?? ''} provider={agent?.provider ?? ''} />
          ) : (
            <EmptyRealBreakdown />
          )}

          <div className="cost-divider" />

          <div className="cost-section-title">
            Демонстрационный пример
            <span className="demo-tag">ДЕМО</span>
          </div>
          <div className="cost-grid">
            <Row label="Провайдер" value={demoCost.provider} demo />
            <Row label="Модель" value={demoCost.model} demo />
            <Row label="Входящие токены" value={fmt(demoCost.inputTokens)} demo />
            <Row label="Выходные токены" value={fmt(demoCost.outputTokens)} demo />
            <Row label="Кэшированные токены" value={fmt(demoCost.cachedTokens)} demo />
            <Row label="Тариф (вход / выход / кэш)" value="не задан" demo />
            <Row label="Валюта тарифа" value={demoCost.currency ?? '—'} demo />
            <Row label="Курс к рублю" value={demoCost.rateRub != null ? String(demoCost.rateRub) : 'не задан'} demo />
            <Row label="Дата и источник курса" value={demoCost.rateSource ?? 'не задан'} demo />
          </div>
          <div className="cost-formula">
            <code className="cost-formula-code">
              стоимость = {fmt(demoCost.inputTokens)} × (тариф не задан) + {fmt(demoCost.outputTokens)} × (тариф не задан) + {fmt(demoCost.cachedTokens)} × (тариф не задан)
            </code>
            <div className="cost-result">
              Итог: <strong>{demoCost.total} {demoCost.totalCurrency}</strong>
              <span className="demo-tag">ДЕМО</span> — пример для проверки интерфейса, не реальный расчёт.
            </div>
          </div>

          <div className="dev-note">
            Реальная стоимость считается из usage провайдера, тарифа модели и курса ЦБ РФ.
            Тарифы и курсы не выдумываются: при отсутствии данных показывается «не рассчитано».
          </div>
        </div>
      </div>
    </div>
  );
}

function RealBreakdown({ usage, model, provider }: { usage: Usage; model: string; provider: string }) {
  const cacheMiss = Math.max(0, usage.input_tokens - usage.cached_tokens);
  const cacheHit = usage.cached_tokens;
  const hasTariff =
    usage.calculated && (usage.tariff_input_miss != null || usage.tariff_output != null);
  const tariffText = hasTariff
    ? `${num(usage.tariff_input_miss)} / ${num(usage.tariff_input_hit)} / ${num(usage.tariff_output)}`
    : 'не задан';
  const peakText = usage.peak == null ? '—' : usage.peak ? 'пиковый' : 'непиковый';

  let resultNode: ReactNode;
  if (usage.calculated && usage.cost != null && usage.cost_rub != null) {
    resultNode = (
      <>
        Итог: <strong>{fmtMoney(usage.cost)} {usage.currency ?? 'USD'}</strong> ≈{' '}
        <strong>{fmtMoney(usage.cost_rub)} RUB</strong>
        <span className="demo-tag">пересчёт</span> по курсу ЦБ {usage.rate_rub} ₽
        {usage.rate_date ? ` на ${usage.rate_date}` : ''}
        {usage.rate_source ? ` (${usage.rate_source})` : ''}
      </>
    );
  } else if (usage.calculated && usage.cost != null) {
    resultNode = (
      <>
        Итог: <strong>{fmtMoney(usage.cost)} {usage.currency ?? 'USD'}</strong>
        <span className="field-hint">Курс рубля не задан — стоимость в исходной валюте.</span>
      </>
    );
  } else {
    resultNode = (
      <>
        Итог: <strong>не рассчитано</strong> — тариф модели не задан (обновите тарифы в «Настройки»).
      </>
    );
  }

  return (
    <>
      <div className="cost-grid">
        <Row label="Провайдер" value={provider || '—'} />
        <Row label="Модель" value={model || '—'} />
        <Row label="Входящие токены (всего)" value={fmt(usage.input_tokens)} />
        <Row label="Входящие из кэша" value={fmt(cacheHit)} />
        <Row label="Входящие без кэша" value={fmt(cacheMiss)} />
        <Row label="Выходные токены" value={fmt(usage.output_tokens)} />
        <Row label="Режим тарифа" value={peakText} />
        <Row label="Тариф (мисс / хит / выход, за 1М)" value={tariffText} />
        <Row label="Валюта тарифа" value={usage.currency ?? '—'} />
        <Row label="Курс к рублю" value={usage.rate_rub != null ? `${usage.rate_rub} ₽` : 'не задан'} />
        <Row label="Номинал валюты" value={usage.rate_nominal != null ? String(usage.rate_nominal) : '—'} />
        <Row label="Дата и источник курса" value={usage.rate_date || usage.rate_source ? `${usage.rate_date} ${usage.rate_source}`.trim() : 'не задан'} />
        <Row label="Источник тарифа" value={usage.tariff_source || 'не задан'} />
      </div>
      <div className="cost-formula">
        <div className="cost-formula-title">Формула расчёта (тариф за 1 000 000 токенов)</div>
        <code className="cost-formula-code">
          стоимость = {fmt(cacheMiss)} × {num(usage.tariff_input_miss)}/1 000 000 +{' '}
          {fmt(cacheHit)} × {num(usage.tariff_input_hit)}/1 000 000 +{' '}
          {fmt(usage.output_tokens)} × {num(usage.tariff_output)}/1 000 000
        </code>
        <div className="cost-result">{resultNode}</div>
      </div>
    </>
  );
}

function EmptyRealBreakdown() {
  return (
    <div className="cost-grid">
      <Row label="Провайдер" value="—" />
      <Row label="Модель" value="—" />
      <Row label="Входящие токены" value="—" />
      <Row label="Выходные токены" value="—" />
      <Row label="Кэшированные токены" value="—" />
      <Row label="Тариф (вход / выход / кэш)" value="не задан" />
      <Row label="Валюта тарифа" value="—" />
      <Row label="Курс к рублю" value="—" />
      <Row label="Дата и источник курса" value="—" />
      <Row label="Источник тарифа" value="—" />
      <div className="cost-formula">
        <div className="cost-formula-title">Формула расчёта</div>
        <code className="cost-formula-code">
          стоимость = вход × тариф(вход)/1 000 000 + выход × тариф(выход)/1 000 000 + кэш × тариф(кэш)/1 000 000
        </code>
        <div className="cost-result">Итог: <strong>не рассчитано</strong> — нет данных usage (API-запрос ещё не выполнен).</div>
      </div>
    </div>
  );
}

function Row({ label, value, demo }: { label: string; value: string; demo?: boolean }) {
  return (
    <div className="cost-row">
      <span className="cost-row-label">{label}</span>
      <span className={`cost-row-value${demo ? ' demo' : ''}`}>{value}</span>
    </div>
  );
}

function fmt(n: number): string {
  return n.toLocaleString('ru-RU');
}

function num(n: number | null | undefined): string {
  return n == null ? '—' : String(n);
}

function fmtMoney(n: number): string {
  if (n === 0) return '0';
  if (Math.abs(n) < 0.000001) return n.toExponential(2);
  return n.toLocaleString('ru-RU', { maximumFractionDigits: 6 });
}
