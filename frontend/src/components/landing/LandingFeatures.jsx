import React from 'react'
import DemoVideo from './DemoVideo'

/* ---------- data ---------- */

const block1 = [
  {
    tag: 'Эксперты',
    title: 'AI-анализ экспертов',
    text: 'Парсинг Telegram-каналов, глубокий AI-профиль, определение ЦА и болей аудитории. Всё — за пару минут.',
    video: 'Демо анализа эксперта',
    videoSrc: '/videos/expert-analysis.mp4',
    poster: '/videos/posters/expert-analysis.jpg',
  },
  {
    tag: 'Офферы',
    title: 'Генерация офферов',
    text: 'Персонализированные коммерческие предложения на основе анализа эксперта, его аудитории и рыночных трендов.',
    video: 'Демо генерации оффера',
    videoSrc: '/videos/offer-generation.mp4',
    poster: '/videos/posters/offer-generation.jpg',
  },
]

const block2 = [
  {
    tag: 'Контент',
    title: 'AI-генератор постов',
    text: 'RAG-поиск по базе знаний, граф знаний и LLM — посты, которые звучат как эксперт, а не как ChatGPT.',
    video: 'Демо генерации поста',
    videoSrc: '/videos/post-generation.mp4',
    poster: '/videos/posters/post-generation.jpg',
  },
  {
    tag: 'Продажи',
    title: 'Отработка возражений',
    text: 'AI-коуч по продажам: загрузите базу возражений, и модель подскажет точный ответ для каждого кейса.',
    video: 'Демо отработки возражений',
    videoSrc: '/videos/objections.mp4',
    poster: '/videos/posters/objections.jpg',
  },
]

const blockSearch = [
  {
    tag: 'Поиск',
    title: 'Поиск эксперта',
    text: 'Автоматический поиск экспертов по нише: BFS-обход Telegram-каналов, анализ аудитории и вовлечённости. Находите идеальных экспертов за минуты вместо дней ручного поиска.',
    video: 'Демо поиска эксперта',
    videoSrc: '/videos/expert-search.mp4',
    poster: '/videos/posters/expert-search.jpg',
  },
  {
    tag: 'Тренды',
    title: 'Поиск трендов',
    text: 'Мониторинг актуальных тем в Telegram-каналах вашей ниши. Отслеживайте, о чём говорят лидеры мнений, и используйте тренды для контента и запусков.',
    video: 'Демо поиска трендов',
  },
]

const tools = [
  { icon: '🎙️', title: 'Транскрибация', text: 'Аудио и видео → текст в реальном времени. WebSocket-прогресс, автоматическая нарезка и склейка.' },
  { icon: '📚', title: 'База знаний RAG', text: 'Загрузка книг и документов, векторный поиск, граф знаний — ваш AI знает всё, что знаете вы.' },
  { icon: '📊', title: 'Презентации', text: 'Конструктор слайдов с AI-контентом. Готовые шаблоны для вебинаров и запусков.' },
  { icon: '🤖', title: 'Telegram-боты', text: 'Опросы, автоматизация, сбор данных от подписчиков — всё через удобный интерфейс.' },
]

/* ---------- sub-components ---------- */

function AlternatingRow({ items }) {
  return (
    <div className="landing-features__alternating">
      {items.map((item, i) => (
        <div className={`landing-feature-row${i % 2 !== 0 ? ' reverse' : ''}`} key={item.title}>
          <div className="landing-feature-row__text">
            <span className="landing-feature-row__tag">{item.tag}</span>
            <h3>{item.title}</h3>
            <p>{item.text}</p>
          </div>
          <div className="landing-feature-row__media">
            <DemoVideo src={item.videoSrc} title={item.video} poster={item.poster} />
          </div>
        </div>
      ))}
    </div>
  )
}

function FeatureCards({ items }) {
  return (
    <div className="landing-feature-cards">
      {items.map((item, i) => (
        <div className="landing-feature-cards__item" key={item.title} style={{ '--i': i }}>
          <span className="landing-feature-row__tag">{item.tag}</span>
          <h3>{item.title}</h3>
          <p>{item.text}</p>
          <div className="landing-feature-cards__media">
            <DemoVideo src={item.videoSrc} title={item.video} poster={item.poster} />
          </div>
        </div>
      ))}
    </div>
  )
}

function CenteredShowcase({ main, secondary }) {
  return (
    <div className="landing-showcase">
      <div className="landing-showcase__main">
        <span className="landing-feature-row__tag">{main.tag}</span>
        <h3>{main.title}</h3>
        <p>{main.text}</p>
        <div className="landing-showcase__media">
          <DemoVideo src={main.videoSrc} title={main.video} poster={main.poster} />
        </div>
      </div>
      <div className="landing-showcase__banner">
        <span className="landing-feature-row__tag">{secondary.tag}</span>
        <div className="landing-showcase__banner-text">
          <h4>{secondary.title}</h4>
          <p>{secondary.text}</p>
        </div>
      </div>
    </div>
  )
}

function CardGrid({ items, columns = 2 }) {
  return (
    <div className={`landing-card-grid landing-card-grid--${columns}`}>
      {items.map((item, i) => (
        <div className="landing-card" key={item.title} style={{ '--i': i }}>
          <span className="landing-card__icon">{item.icon}</span>
          <h4 className="landing-card__title">{item.title}</h4>
          <p className="landing-card__text">{item.text}</p>
        </div>
      ))}
    </div>
  )
}

/* ---------- main ---------- */

export default function LandingFeatures() {
  return (
    <>
      {/* Block 1 — Experts */}
      <section className="landing-section" id="features" data-reveal>
        <div className="landing-container">
          <h2 className="landing-section__heading">Работа с экспертами</h2>
          <p className="landing-section__sub">От парсинга канала до готового оффера — за минуты, а не дни</p>
          <AlternatingRow items={block1} />
        </div>
      </section>

      {/* Block 2 — Content (Feature Cards) */}
      <section className="landing-section landing-section--alt" data-reveal>
        <div className="landing-container">
          <h2 className="landing-section__heading">Создание контента</h2>
          <p className="landing-section__sub">Контент, который звучит как эксперт, а не как бот</p>
          <FeatureCards items={block2} />
        </div>
      </section>

      {/* Block 3 — Search & Trends (Centered Showcase) */}
      <section className="landing-section" data-reveal>
        <div className="landing-container">
          <h2 className="landing-section__heading">Поиск и аналитика</h2>
          <p className="landing-section__sub">Находите экспертов и отслеживайте тренды на автопилоте</p>
          <CenteredShowcase main={blockSearch[0]} secondary={blockSearch[1]} />
        </div>
      </section>

      {/* Block 4 — Tools */}
      <section className="landing-section landing-section--alt" id="tools" data-reveal>
        <div className="landing-container">
          <h2 className="landing-section__heading">Инструменты</h2>
          <p className="landing-section__sub">Всё, что нужно продюсеру — в одной платформе</p>
          <CardGrid items={tools} columns={2} />
        </div>
      </section>
    </>
  )
}
