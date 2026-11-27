import { demoBudget } from '../demo/demoData';
import type { SectionId } from '../types';

const NAV: { id: SectionId; label: string }[] = [
  { id: 'workspace', label: 'Рабочее пространство' },
  { id: 'agents', label: 'Агенты' },
  { id: 'tasks', label: 'Задания' },
  { id: 'tools', label: 'Инструменты' },
  { id: 'analytics', label: 'Аналитика' },
  { id: 'settings', label: 'Настройки' },
];

interface Props {
  activeSection: SectionId;
  onNavigate: (s: SectionId) => void;
}

export default function TopBar({ activeSection, onNavigate }: Props) {
  const pct = Math.min(
    100,
    Math.round((parseInt(demoBudget.spent.replace(/\s/g, '')) / parseInt(demoBudget.limit.replace(/\s/g, ''))) * 100),
  );

  return (
    <header className="topbar">
      <div className="brand">
        <img
          src="/AgentHub_logo.png"
          alt="AI AgentHub"
          className="brand-logo-img"
        />
        <div>
          <div className="brand-title">AI AgentHub</div>
          <div className="brand-subtitle">Платформа ИИ-агентов</div>
        </div>
      </div>

      <nav className="topnav">
        {NAV.map((item) => (
          <button
            key={item.id}
            className={`nav-item${item.id === activeSection ? ' active' : ''}`}
            onClick={() => onNavigate(item.id)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      <div className="topbar-right">
        <div
          className="budget"
          title={
            demoBudget.demo
              ? 'Демонстрационное значение — не реальный расход API'
              : 'Расход токенов'
          }
        >
          <span className="budget-icon">◉</span>
          <span>
            {demoBudget.spent} / {demoBudget.limit} {demoBudget.currency}
          </span>
          {demoBudget.demo && <span className="demo-tag">ДЕМО</span>}
          <span className="budget-bar">
            <span className="budget-bar-fill" style={{ width: `${pct}%` }} />
          </span>
        </div>

        <button className="icon-btn" title="Уведомления">🔔</button>

        <div className="profile">
          <div className="profile-avatar">П</div>
          <span className="profile-name">Локальный пользователь</span>
        </div>
      </div>
    </header>
  );
}
