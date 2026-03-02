import React, { useState, useEffect, useRef } from 'react'

/* ================================================================
   DATA
   ================================================================ */

const expertFeatures = [
  {
    icon: '\u{1F9E0}',
    title: 'AI-анализ экспертов',
    text: 'Парсинг канала и глубокий AI-профиль за минуты',
    accentClass: 'ai',
  },
  {
    icon: '\u{1F4E6}',
    title: 'Генерация офферов',
    text: 'Персональные офферы на основе анализа эксперта',
    accentClass: 'offers',
  },
  {
    icon: '\u{1F6E1}\uFE0F',
    title: 'Отработка возражений',
    text: 'Точные ответы на возражения из вашей базы',
    accentClass: 'objections',
  },
]

const autoSearch = {
  icon: '\u{1F50D}',
  title: 'Авто-Поиск экспертов',
  text: 'Автоматический поиск экспертов по Telegram-каналам',
}

const workspaceLabels = [
  'Рабочий стол',
  'Контент план',
  'Написание поста',
  'Telegram bot',
  'Custdev',
  'Экономика',
  'База знаний',
]

const SCENE_DURATIONS = [3133, 2533, 3767, 3333, 3333, 2933, 3967] // ms, ≈23000ms total

const toolsData = [
  {
    icon: '\u{1F399}\uFE0F',
    title: 'Транскрибация + Выжимка',
    text: 'Аудио и видео в текст с выжимкой',
    accentClass: 'transcription',
  },
  {
    icon: '\u{1F4DD}',
    title: 'Грамматика',
    text: 'Проверка грамматики и стиля текста',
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
      {text && <p className="landing-glass-card__text">{text}</p>}
    </div>
  )
}

function AutoSearchBanner({ data }) {
  return (
    <div className="landing-autosearch-banner">
      <span className="landing-autosearch-banner__icon">{data.icon}</span>
      <div className="landing-autosearch-banner__body">
        <h4 className="landing-autosearch-banner__title">{data.title}</h4>
        {data.text && <p className="landing-autosearch-banner__text">{data.text}</p>}
      </div>
    </div>
  )
}

function WorkspaceLabels({ isVisible }) {
  const [activeIndex, setActiveIndex] = useState(0)

  useEffect(() => {
    if (!isVisible) return
    let idx = 0
    setActiveIndex(0)
    let tid

    const schedule = () => {
      tid = setTimeout(() => {
        idx = (idx + 1) % workspaceLabels.length
        setActiveIndex(idx)
        schedule()
      }, SCENE_DURATIONS[idx])
    }

    schedule()
    return () => clearTimeout(tid)
  }, [isVisible])

  return (
    <div className="landing-workspace-labels">
      {workspaceLabels.map((label, i) => (
        <div
          key={label}
          className={`landing-workspace-label${activeIndex === i ? ' is-active' : ''}`}
          data-index={i}
        >
          <span className="landing-workspace-label__dot" />
          <span className="landing-workspace-label__text">{label}</span>
        </div>
      ))}
    </div>
  )
}

function WorkspaceSection() {
  const sectionRef = useRef(null)
  const videoRef   = useRef(null)
  const [isVisible, setIsVisible] = useState(false)

  useEffect(() => {
    const el = sectionRef.current
    if (!el) return

    const observer = new IntersectionObserver(
      ([entry]) => {
        const visible = entry.isIntersecting
        setIsVisible(visible)
        if (videoRef.current) {
          if (visible) {
            videoRef.current.currentTime = 0
            videoRef.current.play()
          } else {
            videoRef.current.pause()
          }
        }
      },
      { threshold: 0.3 }
    )

    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  return (
    <section ref={sectionRef} className="landing-section landing-section--alt" id="workspace" data-reveal>
      <div className="landing-container">
        <h2 className="landing-section__heading">Работа с экспертом</h2>
        <p className="landing-section__sub">Полноценный рабочий стол для каждого эксперта</p>
        <div className="landing-workspace-layout">
          <div className="landing-video-placeholder landing-video-placeholder--inline">
            <video
              ref={videoRef}
              className="landing-video-placeholder__video"
              src="/videos/WorkspaceDemo.mp4"
              muted
              loop
              playsInline
            />
          </div>
          <WorkspaceLabels isVisible={isVisible} />
        </div>
      </div>
    </section>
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
          <div className="landing-video-placeholder">
            <video
              className="landing-video-placeholder__video"
              src="/videos/ExpertDemo.mp4"
              autoPlay
              muted
              loop
              playsInline
            />
          </div>
          <div className="landing-glass-grid landing-glass-grid--3">
            {expertFeatures.map((f, i) => (
              <GlassCard key={f.title} {...f} index={i} />
            ))}
          </div>
          <AutoSearchBanner data={autoSearch} />
        </div>
      </section>

      {/* ── Section 2: Workspace ── */}
      <WorkspaceSection />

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
