import React from 'react'

/* ================================================================
   DATA
   ================================================================ */

const expertFeatures = [
  {
    icon: '\u{1F9E0}',
    title: 'AI-анализ экспертов',
    text: 'Парсинг Telegram-каналов, глубокий AI-профиль, определение ЦА и болей аудитории. Всё — за пару минут.',
    accentClass: 'ai',
  },
  {
    icon: '\u{1F4E6}',
    title: 'Генерация офферов',
    text: 'Персонализированные коммерческие предложения на основе анализа эксперта, его аудитории и рыночных трендов.',
    accentClass: 'offers',
  },
  {
    icon: '\u{1F6E1}\uFE0F',
    title: 'Отработка возражений',
    text: 'AI-коуч по продажам: загрузите базу возражений, и модель подскажет точный ответ для каждого кейса.',
    accentClass: 'objections',
  },
]

const autoSearch = {
  icon: '\u{1F50D}',
  title: 'Авто-Поиск экспертов',
  text: 'BFS-обход Telegram-каналов, анализ аудитории и вовлечённости. Находите идеальных экспертов за минуты вместо дней ручного поиска.',
}

const workspaceWidgets = [
  {
    icon: '\u{1F4C5}',
    title: 'Контент-план',
    text: 'Календарь постов с AI-подсказками по темам и датам.',
    accentClass: 'content',
  },
  {
    icon: '\u{270D}\uFE0F',
    title: 'Написание поста',
    text: 'RAG-поиск по базе знаний + LLM — посты голосом эксперта.',
    accentClass: 'post',
  },
  {
    icon: '\u{1F916}',
    title: 'Telegram-бот',
    text: 'Опросы, сбор данных от подписчиков через удобный интерфейс.',
    accentClass: 'telegram',
  },
  {
    icon: '\u{1F4CA}',
    title: 'CustDev',
    text: 'Анкетирование аудитории, анализ ответов и сегментация.',
    accentClass: 'custdev',
  },
  {
    icon: '\u{1F4B0}',
    title: 'Экономика',
    text: 'Воронка продаж, контакты и финансовая аналитика запуска.',
    accentClass: 'economics',
  },
  {
    icon: '\u{1F4DA}',
    title: 'База знаний',
    text: 'Загрузка книг и документов, векторный поиск и граф знаний.',
    accentClass: 'knowledge',
  },
  {
    icon: '\u2705',
    title: 'To-Do',
    text: 'Задачи по рабочему пространству эксперта.',
    accentClass: 'todo',
  },
]

const toolsData = [
  {
    icon: '\u{1F399}\uFE0F',
    title: 'Транскрибация + Выжимка',
    text: 'Аудио и видео в текст в реальном времени. WebSocket-прогресс, автонарезка и интеллектуальная выжимка контента.',
    accentClass: 'transcription',
  },
  {
    icon: '\u{1F4DD}',
    title: 'Грамматика',
    text: 'AI-проверка текстов на грамматику, стиль и читаемость. Исправления в один клик.',
    accentClass: 'grammar',
  },
]

/* ================================================================
   SUB-COMPONENTS
   ================================================================ */

function GlassCard({ icon, title, text, accentClass, index = 0 }) {
  return (
    <div
      className={`landing-glass-card landing-glass-card--${accentClass}`}
      style={{ '--i': index }}
    >
      <span className="landing-glass-card__icon">{icon}</span>
      <h4 className="landing-glass-card__title">{title}</h4>
      <p className="landing-glass-card__text">{text}</p>
    </div>
  )
}

function AutoSearchBanner({ data }) {
  return (
    <div className="landing-autosearch-banner">
      <span className="landing-autosearch-banner__icon">{data.icon}</span>
      <div className="landing-autosearch-banner__body">
        <h4 className="landing-autosearch-banner__title">{data.title}</h4>
        <p className="landing-autosearch-banner__text">{data.text}</p>
      </div>
    </div>
  )
}

function VideoPlaceholder({ className }) {
  return (
    <div className={`landing-video-placeholder${className ? ` ${className}` : ''}`}>
      <div className="landing-video-placeholder__play" />
      <span className="landing-video-placeholder__label">Видео скоро</span>
    </div>
  )
}

/* ================================================================
   MAIN COMPONENT
   ================================================================ */

export default function LandingFeatures() {
  return (
    <>
      {/* ── Section 1: Experts ── */}
      <section className="landing-section" id="experts" data-reveal>
        <div className="landing-container">
          <h2 className="landing-section__heading">Подбор эксперта</h2>
          <p className="landing-section__sub">От парсинга канала до готового оффера — за минуты, а не дни</p>
          <div className="landing-glass-grid landing-glass-grid--3">
            {expertFeatures.map((f, i) => (
              <GlassCard key={f.title} {...f} index={i} />
            ))}
          </div>
          <AutoSearchBanner data={autoSearch} />
          <VideoPlaceholder />
        </div>
      </section>

      {/* ── Section 2: Workspace ── */}
      <section className="landing-section landing-section--alt" id="workspace" data-reveal>
        <div className="landing-container">
          <h2 className="landing-section__heading">Работа с экспертом</h2>
          <p className="landing-section__sub">Полноценный рабочий стол для каждого эксперта</p>
          <div className="landing-workspace-layout">
            <VideoPlaceholder className="landing-video-placeholder--inline" />
            <div className="landing-workspace-widgets">
              {workspaceWidgets.map((w, i) => (
                <GlassCard key={w.title} {...w} index={i} />
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ── Section 3: Tools ── */}
      <section className="landing-section" id="tools" data-reveal>
        <div className="landing-container">
          <h2 className="landing-section__heading">Инструменты</h2>
          <p className="landing-section__sub">Дополнительные инструменты для продюсера</p>
          <div className="landing-glass-grid landing-glass-grid--2">
            {toolsData.map((t, i) => (
              <GlassCard key={t.title} {...t} index={i} />
            ))}
          </div>
        </div>
      </section>
    </>
  )
}
