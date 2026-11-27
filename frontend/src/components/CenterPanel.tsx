import { useRef, useState } from 'react';
import type { Agent, Artifact, Message, Metric, Usage } from '../types';
import { formatTime } from '../format';
import { demoMetrics } from '../demo/demoData';
import { api } from '../api';

const EXPORT_FORMATS = [
  { id: 'docx', label: 'Word (DOCX)' },
  { id: 'xlsx', label: 'Excel (XLSX)' },
  { id: 'pdf', label: 'PDF' },
  { id: 'pptx', label: 'PowerPoint (PPTX)' },
  { id: 'csv', label: 'CSV' },
  { id: 'txt', label: 'Текст (TXT)' },
  { id: 'md', label: 'Markdown (MD)' },
  { id: 'html', label: 'HTML' },
  { id: 'json', label: 'JSON' },
];

interface PendingAttachment {
  id: string;
  name: string;
  size: number;
  status: 'uploading' | 'uploaded' | 'error';
  error?: string;
}

interface Props {
  agent: Agent | null;
  conversationId: string | null;
  messages: Message[];
  messagesLoading: boolean;
  sendNote: string | null;
  usage: Usage | null;
  artifacts: Artifact[];
  canSend: boolean;
  onSend: (content: string, attachmentIds: string[]) => void;
  onExport: (messageId: string, format: string) => Promise<Artifact>;
  onOpenCost: () => void;
}

export default function CenterPanel({
  agent,
  conversationId,
  messages,
  messagesLoading,
  sendNote,
  usage,
  artifacts,
  canSend,
  onSend,
  onExport,
  onOpenCost,
}: Props) {
  const [progressOpen, setProgressOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [attachments, setAttachments] = useState<PendingAttachment[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [exportFor, setExportFor] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const recognitionRef = useRef<any>(null);

  const uploadedIds = attachments.filter((a) => a.status === 'uploaded').map((a) => a.id);

  const handleExport = async (format: string) => {
    if (!exportFor) return;
    setExporting(true);
    setExportError(null);
    try {
      await onExport(exportFor, format);
      setExportFor(null);
    } catch (e) {
      setExportError(e instanceof Error ? e.message : String(e));
    } finally {
      setExporting(false);
    }
  };

  const submit = () => {
    const text = draft.trim();
    if ((!text && uploadedIds.length === 0) || !canSend) return;
    onSend(text, uploadedIds);
    setDraft('');
    setAttachments([]);
  };

  const handleFiles = async (files: FileList | File[]) => {
    if (!conversationId) return;
    const list = Array.from(files);
    for (const file of list) {
      const tempId = `tmp-${Date.now()}-${Math.random().toString(36).slice(2)}`;
      setAttachments((prev) => [
        ...prev,
        { id: tempId, name: file.name, size: file.size, status: 'uploading' },
      ]);
      try {
        const [att] = await api.uploadAttachments(conversationId, [file]);
        setAttachments((prev) =>
          prev.map((a) => (a.id === tempId ? { ...a, id: att.id, status: 'uploaded' } : a)),
        );
      } catch (e) {
        const msg = e instanceof Error ? e.message : String(e);
        setAttachments((prev) =>
          prev.map((a) => (a.id === tempId ? { ...a, status: 'error', error: msg } : a)),
        );
      }
    }
  };

  const removeAttachment = (id: string) => {
    const att = attachments.find((a) => a.id === id);
    if (att && att.status === 'uploaded') {
      api.deleteAttachment(id).catch(() => {});
    }
    setAttachments((prev) => prev.filter((a) => a.id !== id));
  };

  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(true);
  };
  const onDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
  };
  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files);
  };

  // --- Голосовой ввод (Web Speech API, ru-RU) ---
  const startVoice = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setVoiceError(
        'Распознавание речи недоступно в этом браузере. Используйте Chrome или Edge на 127.0.0.1.',
      );
      return;
    }
    const rec = new SR();
    rec.lang = 'ru-RU';
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = (e: any) => {
      let finalText = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) finalText += e.results[i][0].transcript;
      }
      if (finalText) {
        const t = finalText.trim();
        setDraft((prev) => (prev ? prev + ' ' + t : t));
      }
    };
    rec.onend = () => setListening(false);
    rec.onerror = (ev: any) => {
      setListening(false);
      setVoiceError(`Ошибка распознавания: ${ev?.error || 'неизвестно'}`);
    };
    try {
      rec.start();
      recognitionRef.current = rec;
      setListening(true);
      setVoiceError(null);
    } catch (err) {
      setVoiceError(`Не удалось запустить распознавание: ${err instanceof Error ? err.message : err}`);
    }
  };

  const stopVoice = () => {
    try {
      recognitionRef.current?.stop();
    } catch {
      /* ignore */
    }
    setListening(false);
  };

  const cancelVoice = () => {
    try {
      recognitionRef.current?.abort?.();
      recognitionRef.current?.stop?.();
    } catch {
      /* ignore */
    }
    setListening(false);
  };

  const metrics: Metric[] = usage ? buildMetrics(usage) : demoMetrics;
  const isDemo = !usage;

  return (
    <main className="center-panel">
      <div className="center-header">
        <div>
          <div className="center-header-title">{agent ? agent.name : 'Выберите агента'}</div>
          <div className="center-header-purpose">
            {agent ? agent.purpose || '—' : 'Агент не выбран'}
          </div>
        </div>
        <div className="model-select-wrap">
          {isDemo && <span className="demo-badge">Демо</span>}
          {agent && <span className="model-chip">{agent.model || 'Модель не выбрана'}</span>}
        </div>
      </div>

      <div className="messages">
        {messagesLoading && <div className="chat-hint">Загрузка…</div>}
        {!messagesLoading && messages.length === 0 && (
          <div className="chat-hint">
            {agent
              ? 'Нет сообщений. Напишите задание ниже.'
              : 'Выберите агента слева и создайте новый чат.'}
          </div>
        )}
        {messages.map((m) => {
          const msgArtifacts = artifacts.filter((a) => a.message_id === m.id);
          return (
            <div key={m.id} className={`message ${m.role}`}>
              {m.role === 'agent' && m.status === 'error' && !m.content ? (
                <div className="message-bubble error-bubble">Ошибка запроса к API</div>
              ) : (
                <div className="message-bubble">{m.content}</div>
              )}
              {m.attachments && m.attachments.length > 0 && (
                <div className="message-attachments">
                  {m.attachments.map((a) => (
                    <a
                      key={a.id}
                      className="message-attachment-chip"
                      href={api.attachmentUrl(a.id)}
                      target="_blank"
                      rel="noreferrer"
                      title={`${a.original_name} (${fmtSize(a.size_bytes)})`}
                    >
                      📎 {a.original_name}
                    </a>
                  ))}
                </div>
              )}
              {msgArtifacts.length > 0 && (
                <div className="message-artifacts">
                  {msgArtifacts.map((a) => (
                    <div key={a.id} className="artifact-card">
                      <span className="artifact-icon">📄</span>
                      <div className="artifact-info">
                        <div className="artifact-name">{a.name}</div>
                        <div className="artifact-meta">
                          {a.kind.toUpperCase()} · {fmtSize(a.size_bytes)}
                        </div>
                      </div>
                      <a
                        className="artifact-download"
                        href={api.artifactUrl(a.id)}
                        target="_blank"
                        rel="noreferrer"
                        title="Скачать"
                      >
                        ⬇ Скачать
                      </a>
                    </div>
                  ))}
                </div>
              )}
              {m.role === 'agent' && m.content && (
                <button
                  className="save-as-btn"
                  title="Сохранить ответ в файл"
                  onClick={() => {
                    setExportFor(m.id);
                    setExportError(null);
                  }}
                >
                  💾 Сохранить как…
                </button>
              )}
              <div className="message-meta">
                <span>{formatTime(m.created_at)}</span>
                {m.role === 'agent' && m.status && (
                  <span className={`status-chip ${m.status}`}>{m.status}</span>
                )}
              </div>
            </div>
          );
        })}

        {sendNote && (
          <div className="send-note">
            <span className="send-note-icon">⚠</span> {sendNote}
          </div>
        )}
      </div>

      <WorkProgress open={progressOpen} onToggle={() => setProgressOpen((v) => !v)} />

      <div className="metrics-row">
        {metrics.map((m) =>
          m.label === 'Стоимость' ? (
            <button
              key={m.label}
              className="metric-card clickable"
              onClick={onOpenCost}
              title="Детализация стоимости"
            >
              <div className="metric-label">
                {m.label}
                {m.demo && <span className="demo-tag">ДЕМО</span>}
              </div>
              <div className="metric-value">
                {m.value}
                <span className="unit">{m.unit}</span>
              </div>
            </button>
          ) : (
            <div key={m.label} className="metric-card">
              <div className="metric-label">
                {m.label}
                {m.demo && <span className="demo-tag">ДЕМО</span>}
              </div>
              <div className="metric-value">
                {m.value}
                <span className="unit">{m.unit}</span>
              </div>
            </div>
          ),
        )}
      </div>

      <div className="composer">
        {attachments.length > 0 && (
          <div className="attachment-list">
            {attachments.map((a) => (
              <div key={a.id} className={`attachment-item ${a.status}`}>
                <span className="attachment-ext">{extOf(a.name)}</span>
                <div className="attachment-info">
                  <div className="attachment-name">{a.name}</div>
                  <div className="attachment-meta">
                    {fmtSize(a.size)}
                    {a.status === 'uploading' && ' · загрузка…'}
                    {a.status === 'uploaded' && ' · загружен'}
                    {a.status === 'error' && <span className="attachment-error"> · ошибка: {a.error}</span>}
                  </div>
                </div>
                <button
                  className="attachment-remove"
                  title="Удалить вложение"
                  onClick={() => removeAttachment(a.id)}
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        )}

        <div
          className={`composer-box${dragActive ? ' drag-active' : ''}`}
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
        >
          {dragActive && <div className="drop-hint">Отпустите файлы для прикрепления</div>}
          <input
            ref={fileInputRef}
            type="file"
            multiple
            style={{ display: 'none' }}
            onChange={(e) => {
              if (e.target.files) handleFiles(e.target.files);
              e.target.value = '';
            }}
          />
          <button
            className="attach-btn"
            title="Прикрепить файл"
            disabled={!canSend}
            onClick={() => fileInputRef.current?.click()}
          >
            📎
          </button>
          <button
            className={`attach-btn mic-btn${listening ? ' listening' : ''}`}
            title={listening ? 'Остановить запись' : 'Голосовой ввод (ru-RU)'}
            disabled={!canSend}
            onClick={listening ? stopVoice : startVoice}
          >
            {listening ? '⏹' : '🎤'}
          </button>
          <textarea
            className="composer-input"
            placeholder={
              canSend ? 'Введите задание для агента…' : 'Сначала создайте новый чат'
            }
            value={draft}
            disabled={!canSend}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                submit();
              }
            }}
          />
          <button className="send-btn" onClick={submit} disabled={!canSend}>
            Отправить
          </button>
        </div>

        {listening && (
          <div className="voice-status">
            <span className="voice-pulse" /> Идёт распознавание речи…
            <button className="action-btn voice-cancel" onClick={cancelVoice}>
              Отменить
            </button>
          </div>
        )}
        {voiceError && <div className="field-hint legacy-warn">{voiceError}</div>}
        <div className="voice-note">
          Голосовой ввод использует сервис распознавания браузера (Chrome/Edge); аудио может передаваться
          внешнему сервису и не сохраняется на диск.
        </div>
      </div>

      {exportFor && (
        <div className="modal-overlay" onClick={() => setExportFor(null)}>
          <div className="modal-box modal-box-sm" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <span className="modal-title">Сохранить как…</span>
              <button className="modal-close" onClick={() => setExportFor(null)}>✕</button>
            </div>
            <div className="modal-body">
              <div className="export-formats">
                {EXPORT_FORMATS.map((f) => (
                  <button
                    key={f.id}
                    className="export-format-btn"
                    disabled={exporting}
                    onClick={() => handleExport(f.id)}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
              {exportError && <div className="form-error">{exportError}</div>}
              {exporting && <div className="field-hint">Создание файла…</div>}
            </div>
          </div>
        </div>
      )}
    </main>
  );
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

function buildMetrics(usage: Usage): Metric[] {
  const totalTokens = usage.input_tokens + usage.output_tokens;
  let costValue: string;
  let costUnit: string;
  if (usage.calculated && usage.cost_rub != null) {
    costValue = fmtMoney(usage.cost_rub);
    costUnit = '₽';
  } else if (usage.calculated && usage.cost != null) {
    costValue = fmtMoney(usage.cost);
    costUnit = usage.currency ?? '';
  } else {
    costValue = 'не рассчитано';
    costUnit = '';
  }
  return [
    { label: 'Токены', value: fmtInt(totalTokens), unit: 'tok' },
    { label: 'Стоимость', value: costValue, unit: costUnit },
    { label: 'Длительность', value: fmtDuration(usage.duration_ms), unit: 'с' },
  ];
}

function fmtInt(n: number): string {
  return n.toLocaleString('ru-RU');
}

function fmtMoney(n: number): string {
  if (n === 0) return '0';
  if (Math.abs(n) < 0.000001) return n.toExponential(2);
  return n.toLocaleString('ru-RU', { maximumFractionDigits: 6 });
}

function fmtDuration(ms: number): string {
  const sec = ms / 1000;
  return sec < 1 ? sec.toFixed(2) : sec.toFixed(1);
}

function WorkProgress({ open, onToggle }: { open: boolean; onToggle: () => void }) {
  return (
    <div className="work-progress">
      <button className="work-progress-toggle" onClick={onToggle} aria-expanded={open}>
        <span className="work-progress-title">Ход работы агента</span>
        <span className="work-progress-summary">Шагов пока нет</span>
        <span className={`work-progress-arrow${open ? ' open' : ''}`}>▾</span>
      </button>
      {open && (
        <div className="work-steps">
          <div className="work-step">
            <span className="work-step-marker done" />
            <span className="work-step-detail">Пока нет выполненных шагов</span>
          </div>
        </div>
      )}
    </div>
  );
}
