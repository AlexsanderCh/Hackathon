import type { Agent, Conversation } from '../types';
import { formatDateTime } from '../format';

interface Props {
  agents: Agent[];
  agentsLoading: boolean;
  agentsError: string | null;
  selectedAgentId: string | null;
  onSelectAgent: (id: string) => void;
  conversations: Conversation[];
  selectedConvId: string | null;
  onSelectConversation: (id: string) => void;
  onNewChat: () => void;
  onCreateAgent: () => void;
  onEditAgent: (agent: Agent) => void;
  onDeleteAgent: (agent: Agent) => void;
}

export default function LeftPanel({
  agents,
  agentsLoading,
  agentsError,
  selectedAgentId,
  onSelectAgent,
  conversations,
  selectedConvId,
  onSelectConversation,
  onNewChat,
  onCreateAgent,
  onEditAgent,
  onDeleteAgent,
}: Props) {
  return (
    <aside className="left-panel">
      <div className="left-scroll">
        <button className="new-chat-btn" onClick={onNewChat}>
          <span>＋</span> Новый чат
        </button>

        <div className="section-label">Мои агенты</div>
        <div className="agent-list">
          {agentsLoading && <div className="left-hint">Загрузка агентов…</div>}
          {agentsError && <div className="left-hint error">{agentsError}</div>}
          {!agentsLoading && !agentsError && agents.length === 0 && (
            <div className="left-hint">Нет агентов. Создайте первого.</div>
          )}
          {agents.map((agent) => (
            <div
              key={agent.id}
              className={`agent-item${agent.id === selectedAgentId ? ' active' : ''}`}
            >
              <button
                className="agent-item-main"
                onClick={() => onSelectAgent(agent.id)}
                title={agent.purpose}
              >
                <span className="agent-item-icon">{agent.name.charAt(0)}</span>
                <span className="agent-item-text">
                  <span className="agent-item-name">{agent.name}</span>
                  <span className="agent-item-purpose">
                    {agent.model || 'Модель не выбрана'}
                  </span>
                </span>
              </button>
              <div className="agent-item-actions">
                <button
                  className="agent-action"
                  title="Изменить"
                  onClick={() => onEditAgent(agent)}
                >
                  ✎
                </button>
                <button
                  className="agent-action"
                  title="Удалить"
                  onClick={() => onDeleteAgent(agent)}
                >
                  🗑
                </button>
              </div>
            </div>
          ))}
        </div>
        <button className="create-agent-btn" onClick={onCreateAgent}>
          ＋ Создать агента
        </button>

        <div className="section-label">История заданий</div>
        {conversations.length === 0 && <div className="left-hint">Пока нет заданий</div>}
        {conversations.map((conv) => (
          <button
            key={conv.id}
            className={`link-item${conv.id === selectedConvId ? ' active' : ''}`}
            onClick={() => onSelectConversation(conv.id)}
          >
            ▸ {conv.title} · {formatDateTime(conv.created_at)}
          </button>
        ))}
      </div>

      <div className="platform-status">
        <span className="status-dot" />
        Локальная платформа · Работает
      </div>
    </aside>
  );
}
