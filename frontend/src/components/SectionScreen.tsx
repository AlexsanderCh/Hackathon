import { SECTIONS } from '../sections';
import type { SectionId } from '../types';

interface Props {
  section: SectionId;
  onNavigate: (s: SectionId) => void;
  onResetLayout: () => void;
}

export default function SectionScreen({ section, onNavigate, onResetLayout }: Props) {
  const info = SECTIONS.find((s) => s.id === section);

  if (!info) {
    return <div className="section-screen">Раздел не найден</div>;
  }

  return (
    <main className="section-screen">
      <div className="section-screen-inner">
        <div className="section-head-row">
          <h1 className="section-title">{info.title}</h1>
          <span className="demo-badge">Демо</span>
        </div>
        <p className="section-desc">{info.description}</p>

        <div className="section-label">Предусмотренный состав функций (по ТЗ)</div>
        <ul className="section-features">
          {info.features.map((f, i) => (
            <li key={i} className="section-feature">
              {f}
            </li>
          ))}
        </ul>

        <div className="dev-note">
          Раздел находится в разработке. Реализация — на этапах 2–5 (SQLite, агенты,
          задания, инструменты, аналитика, настройки). На этом экране показан только состав
          будущих функций; реальные данные здесь не отображаются.
        </div>

        {section === 'settings' && (
          <div className="settings-actions">
            <button className="action-btn" onClick={onResetLayout}>
              ↺ Восстановить стандартные пропорции колонок
            </button>
            <button
              className="action-btn"
              disabled
              title="Будет доступно после подключения API-ключа (этап 3A)"
            >
              ⟳ Обновить каталог моделей (этап 3A)
            </button>
            <button className="action-btn" onClick={() => onNavigate('workspace')}>
              ← Вернуться в рабочее пространство
            </button>
          </div>
        )}
      </div>
    </main>
  );
}
