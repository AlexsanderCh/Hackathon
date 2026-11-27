import { useState } from 'react';
import type { Artifact, Attachment, Usage } from '../types';
import { api } from '../api';

type TabId = 'result' | 'files' | 'log' | 'usage';

const TABS: { id: TabId; label: string }[] = [
  { id: 'result', label: 'Результат' },
  { id: 'files', label: 'Файлы' },
  { id: 'log', label: 'Журнал' },
  { id: 'usage', label: 'Токены и расходы' },
];

interface Props {
  collapsed: boolean;
  onToggle: () => void;
  usage: Usage | null;
  attachments: Attachment[];
  artifacts: Artifact[];
}

export default function RightPanel({ collapsed, onToggle, usage, attachments, artifacts }: Props) {
  const [tab, setTab] = useState<TabId>('result');

  if (collapsed) {
    return (
      <aside className="right-panel collapsed">
        <div className="right-strip">
          <button className="expand-btn" onClick={onToggle} title="Развернуть">
            Развернуть
          </button>
        </div>
      </aside>
    );
  }

  return (
    <aside className="right-panel">
      <div className="right-header">
        <span className="right-title">Результаты</span>
        <button className="collapse-btn" onClick={onToggle}>
          Свернуть
        </button>
      </div>

      <div className="right-tabs">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={`tab${tab === t.id ? ' active' : ''}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="right-content">
        {tab === 'result' && (
          <EmptyState
            icon="◈"
            title="Нет сформированных результатов"
            text="После выполнения задания здесь появятся выводы, метрики, графики и таблицы."
          />
        )}
        {tab === 'files' &&
          (attachments.length > 0 || artifacts.length > 0 ? (
            <div className="file-list">
              {artifacts.map((a) => (
                <a
                  key={`art-${a.id}`}
                  className="file-item"
                  href={api.artifactUrl(a.id)}
                  target="_blank"
                  rel="noreferrer"
                  title={`Скачать ${a.name}`}
                >
                  <span className="file-ext">{extOf(a.name)}</span>
                  <span className="file-info">
                    <span className="file-name">{a.name}</span>
                    <span className="file-meta">{fmtSize(a.size_bytes)}</span>
                  </span>
                  <span className="file-kind out">выход</span>
                </a>
              ))}
              {attachments.map((a) => (
                <a
                  key={`att-${a.id}`}
                  className="file-item"
                  href={api.attachmentUrl(a.id)}
                  target="_blank"
                  rel="noreferrer"
                  title={`Скачать ${a.original_name}`}
                >
                  <span className="file-ext">{extOf(a.original_name)}</span>
                  <span className="file-info">
                    <span className="file-name">{a.original_name}</span>
                    <span className="file-meta">{fmtSize(a.size_bytes)}</span>
                  </span>
                  <span className={`file-kind ${a.kind}`}>вход</span>
                </a>
              ))}
            </div>
          ) : (
            <EmptyState
              icon="▤"
              title="Нет файлов"
              text="Прикреплённые и созданные агентом файлы появятся здесь."
            />
          ))}
        {tab === 'log' && (
          <EmptyState
            icon="☰"
            title="Нет записей журнала"
            text="Этапы работы и вызовы инструментов появятся здесь после запуска."
          />
        )}
        {tab === 'usage' &&
          (usage ? (
            <UsageSummary usage={usage} />
          ) : (
            <EmptyState
              icon="◉"
              title="Нет данных о расходе"
              text="Данные о токенах и стоимости появятся после реального API-запроса (этап 3A)."
            />
          ))}
      </div>
    </aside>
  );
}

function EmptyState({ icon, title, text }: { icon: string; title: string; text: string }) {
  return (
    <div className="empty-state">
      <div className="empty-state-icon">{icon}</div>
      <div className="empty-state-title">{title}</div>
      <div className="empty-state-text">{text}</div>
    </div>
  );
}

function UsageSummary({ usage }: { usage: Usage }) {
  const costText = usage.calculated
    ? usage.cost_rub != null
      ? `${fmtMoney(usage.cost_rub)} ₽`
      : `${fmtMoney(usage.cost ?? 0)} ${usage.currency ?? ''}`
    : 'не рассчитано';
  return (
    <div className="usage-summary">
      <div className="usage-total">
        <div className="usage-total-label">Стоимость</div>
        <div className="usage-total-value">{costText}</div>
      </div>
      <table className="data-table">
        <tbody>
          <tr><td>Входящие токены</td><td>{usage.input_tokens.toLocaleString('ru-RU')}</td></tr>
          <tr><td>Выходные токены</td><td>{usage.output_tokens.toLocaleString('ru-RU')}</td></tr>
          <tr><td>Кэшированные токены</td><td>{usage.cached_tokens.toLocaleString('ru-RU')}</td></tr>
          <tr><td>Длительность</td><td>{fmtDuration(usage.duration_ms)}</td></tr>
          <tr><td>Валюта тарифа</td><td>{usage.currency ?? '—'}</td></tr>
          <tr><td>Курс к рублю</td><td>{usage.rate_rub != null ? String(usage.rate_rub) : '—'}</td></tr>
        </tbody>
      </table>
    </div>
  );
}

function fmtMoney(n: number): string {
  if (n === 0) return '0';
  if (Math.abs(n) < 0.000001) return n.toExponential(2);
  return n.toLocaleString('ru-RU', { maximumFractionDigits: 6 });
}

function fmtDuration(ms: number): string {
  const sec = ms / 1000;
  return sec < 1 ? `${sec.toFixed(2)} с` : `${sec.toFixed(1)} с`;
}

function extOf(name: string): string {
  const i = name.lastIndexOf('.');
  return i >= 0 ? name.slice(i + 1).toUpperCase().slice(0, 5) : 'FILE';
}

function fmtSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}
