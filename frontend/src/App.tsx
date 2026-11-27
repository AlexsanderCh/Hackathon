import { useCallback, useEffect, useRef, useState } from 'react';
import TopBar from './components/TopBar';
import LeftPanel from './components/LeftPanel';
import CenterPanel from './components/CenterPanel';
import RightPanel from './components/RightPanel';
import SectionScreen from './components/SectionScreen';
import SettingsScreen from './components/SettingsScreen';
import AgentForm from './components/AgentForm';
import ConfirmDialog from './components/ConfirmDialog';
import CostModal from './components/CostModal';
import { api } from './api';
import type { Agent, AgentInput, Artifact, Attachment, Conversation, Message, SectionId, Usage } from './types';

// Параметры изменения ширины колонок.
const MIN_LEFT = 200;
const MAX_LEFT = 520;
const MIN_CENTER = 380;
const MIN_RIGHT = 300;
const MAX_RIGHT = 640;
const DEFAULT_LEFT = 280;
const DEFAULT_RIGHT = 400;
const DIVIDER_W = 6;
const COLLAPSED_RIGHT = 40;

const LEFT_KEY = 'agenthub.leftWidth';
const RIGHT_KEY = 'agenthub.rightWidth';

function loadNum(key: string, def: number): number {
  try {
    const raw = localStorage.getItem(key);
    if (raw == null) return def;
    const n = Number(raw);
    return Number.isFinite(n) ? n : def;
  } catch {
    return def;
  }
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.min(hi, Math.max(lo, v));
}

export default function App() {
  const [section, setSection] = useState<SectionId>('workspace');

  // Агенты
  const [agents, setAgents] = useState<Agent[]>([]);
  const [agentsLoading, setAgentsLoading] = useState(true);
  const [agentsError, setAgentsError] = useState<string | null>(null);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);

  // Беседы и сообщения
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [messagesLoading, setMessagesLoading] = useState(false);
  const [sendNote, setSendNote] = useState<string | null>(null);
  const [lastUsage, setLastUsage] = useState<Usage | null>(null);
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);

  // UI-модальные окна
  const [agentForm, setAgentForm] = useState<{ open: boolean; agent: Agent | null }>({
    open: false,
    agent: null,
  });
  const [confirmDelete, setConfirmDelete] = useState<Agent | null>(null);
  const [costModalOpen, setCostModalOpen] = useState(false);

  // Ширина колонок + сворачивание правой панели
  const [rightCollapsed, setRightCollapsed] = useState(false);
  const [leftWidth, setLeftWidth] = useState(() => loadNum(LEFT_KEY, DEFAULT_LEFT));
  const [rightWidth, setRightWidth] = useState(() => loadNum(RIGHT_KEY, DEFAULT_RIGHT));

  const leftRef = useRef(leftWidth);
  leftRef.current = leftWidth;
  const rightRef = useRef(rightWidth);
  rightRef.current = rightWidth;

  useEffect(() => {
    try {
      localStorage.setItem(LEFT_KEY, String(leftWidth));
    } catch {
      /* ignore */
    }
  }, [leftWidth]);
  useEffect(() => {
    try {
      localStorage.setItem(RIGHT_KEY, String(rightWidth));
    } catch {
      /* ignore */
    }
  }, [rightWidth]);

  const drag = useRef<{ side: 'left' | 'right'; startX: number; startW: number } | null>(null);
  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      const d = drag.current;
      if (!d) return;
      const delta = e.clientX - d.startX;
      if (d.side === 'left') setLeftWidth(clamp(d.startW + delta, MIN_LEFT, MAX_LEFT));
      else setRightWidth(clamp(d.startW - delta, MIN_RIGHT, MAX_RIGHT));
    };
    const onUp = () => {
      drag.current = null;
      document.body.classList.remove('is-resizing');
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    window.addEventListener('pointercancel', onUp);
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
      window.removeEventListener('pointercancel', onUp);
    };
  }, []);

  const beginDrag = (side: 'left' | 'right') => (e: React.PointerEvent) => {
    e.preventDefault();
    drag.current = {
      side,
      startX: e.clientX,
      startW: side === 'left' ? leftRef.current : rightRef.current,
    };
    document.body.classList.add('is-resizing');
  };

  const resetLayout = () => {
    setLeftWidth(DEFAULT_LEFT);
    setRightWidth(DEFAULT_RIGHT);
    setRightCollapsed(false);
    try {
      localStorage.removeItem(LEFT_KEY);
      localStorage.removeItem(RIGHT_KEY);
    } catch {
      /* ignore */
    }
  };

  // Загрузка агентов
  useEffect(() => {
    api
      .listAgents()
      .then((list) => {
        setAgents(list);
        if (list.length && !selectedAgentId) setSelectedAgentId(list[0].id);
      })
      .catch((e) => setAgentsError(String(e?.message ?? e)))
      .finally(() => setAgentsLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Загрузка бесед при смене агента
  useEffect(() => {
    if (!selectedAgentId) {
      setConversations([]);
      setSelectedConvId(null);
      setMessages([]);
      return;
    }
    api
      .listConversations(selectedAgentId)
      .then((cs) => {
        setConversations(cs);
        setSelectedConvId(cs.length ? cs[cs.length - 1].id : null);
      })
      .catch(() => setConversations([]));
  }, [selectedAgentId]);

  // Загрузка сообщений при смене беседы
  useEffect(() => {
    if (!selectedConvId) {
      setMessages([]);
      setSendNote(null);
      setLastUsage(null);
      setAttachments([]);
      setArtifacts([]);
      return;
    }
    setMessagesLoading(true);
    setLastUsage(null);
    setAttachments([]);
    setArtifacts([]);
    api
      .listMessages(selectedConvId)
      .then((ms) => setMessages(ms))
      .catch(() => setMessages([]))
      .finally(() => setMessagesLoading(false));
    api
      .listAttachments(selectedConvId)
      .then((as) => setAttachments(as))
      .catch(() => setAttachments([]));
    api
      .listArtifacts(selectedConvId)
      .then((arts) => setArtifacts(arts))
      .catch(() => setArtifacts([]));
  }, [selectedConvId]);

  const refreshAgents = useCallback(() => {
    return api.listAgents().then((list) => setAgents(list)).catch(() => {});
  }, []);

  // --- Агенты ---
  const handleSaveAgent = async (data: AgentInput, editingId: string | null) => {
    if (editingId) {
      await api.updateAgent(editingId, data);
    } else {
      const created = await api.createAgent(data);
      setSelectedAgentId(created.id);
    }
    await refreshAgents();
    setAgentForm({ open: false, agent: null });
  };

  const handleConfirmDelete = async () => {
    if (!confirmDelete) return;
    const id = confirmDelete.id;
    await api.deleteAgent(id).catch(() => {});
    setConfirmDelete(null);
    if (selectedAgentId === id) setSelectedAgentId(null);
    await refreshAgents();
  };

  // --- Беседы ---
  const handleNewChat = async () => {
    if (!selectedAgentId) return;
    try {
      const conv = await api.createConversation(selectedAgentId, 'Новый чат');
      const cs = await api.listConversations(selectedAgentId);
      setConversations(cs);
      setSelectedConvId(conv.id);
      setSendNote(null);
    } catch {
      /* ignore */
    }
  };

  const handleSend = async (content: string, attachmentIds: string[]) => {
    if (!selectedConvId) return;
    try {
      const result = await api.sendMessage(selectedConvId, content, attachmentIds);
      setSendNote(result.note || null);
      if (result.usage) setLastUsage(result.usage);
      // Сообщения (пользовательское + ответ агента) уже сохранены в SQLite —
      // перезагружаем, чтобы получить актуальные id/время/статус/вложения.
      const msgs = await api.listMessages(selectedConvId);
      setMessages(msgs);
      const atts = await api.listAttachments(selectedConvId);
      setAttachments(atts);
      const arts = await api.listArtifacts(selectedConvId);
      setArtifacts(arts);
    } catch (e) {
      setSendNote(`Ошибка отправки: ${e instanceof Error ? e.message : e}`);
    }
  };

  const handleExport = async (messageId: string, format: string): Promise<Artifact> => {
    if (!selectedConvId) throw new Error('Беседа не выбрана');
    const art = await api.exportMessage(selectedConvId, messageId, format);
    const arts = await api.listArtifacts(selectedConvId);
    setArtifacts(arts);
    return art;
  };

  const selectedAgent = agents.find((a) => a.id === selectedAgentId) ?? null;

  return (
    <div className="app">
      <TopBar activeSection={section} onNavigate={setSection} />

      {section === 'workspace' ? (
        <div
          className="app-body"
          style={{
            gridTemplateColumns: `${leftWidth}px ${DIVIDER_W}px minmax(${MIN_CENTER}px, 1fr) ${DIVIDER_W}px ${
              rightCollapsed ? COLLAPSED_RIGHT : rightWidth
            }px`,
          }}
        >
          <LeftPanel
            agents={agents}
            agentsLoading={agentsLoading}
            agentsError={agentsError}
            selectedAgentId={selectedAgentId}
            onSelectAgent={setSelectedAgentId}
            conversations={conversations}
            selectedConvId={selectedConvId}
            onSelectConversation={setSelectedConvId}
            onNewChat={handleNewChat}
            onCreateAgent={() => setAgentForm({ open: true, agent: null })}
            onEditAgent={(agent) => setAgentForm({ open: true, agent })}
            onDeleteAgent={(agent) => setConfirmDelete(agent)}
          />
          <div className="divider" onPointerDown={beginDrag('left')} role="separator" />
          <CenterPanel
            agent={selectedAgent}
            conversationId={selectedConvId}
            messages={messages}
            messagesLoading={messagesLoading}
            sendNote={sendNote}
            usage={lastUsage}
            artifacts={artifacts}
            canSend={!!selectedConvId}
            onSend={handleSend}
            onExport={handleExport}
            onOpenCost={() => setCostModalOpen(true)}
          />
          <div className="divider" onPointerDown={beginDrag('right')} role="separator" />
          <RightPanel
            collapsed={rightCollapsed}
            onToggle={() => setRightCollapsed((v) => !v)}
            usage={lastUsage}
            attachments={attachments}
            artifacts={artifacts}
          />
        </div>
      ) : section === 'settings' ? (
        <SettingsScreen onNavigate={() => setSection('workspace')} onResetLayout={resetLayout} />
      ) : (
        <SectionScreen section={section} onNavigate={setSection} onResetLayout={resetLayout} />
      )}

      {agentForm.open && (
        <AgentForm
          agent={agentForm.agent}
          onClose={() => setAgentForm({ open: false, agent: null })}
          onSave={handleSaveAgent}
        />
      )}

      {confirmDelete && (
        <ConfirmDialog
          title="Удалить агента"
          message={`Удалить агента «${confirmDelete.name}»? Связанные беседы и история будут удалены.`}
          confirmLabel="Удалить"
          onCancel={() => setConfirmDelete(null)}
          onConfirm={handleConfirmDelete}
        />
      )}

      {costModalOpen && (
        <CostModal agent={selectedAgent} usage={lastUsage} onClose={() => setCostModalOpen(false)} />
      )}
    </div>
  );
}
