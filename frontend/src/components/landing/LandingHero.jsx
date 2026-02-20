import React from 'react'
import { Link } from 'react-router-dom'
import DemoVideo from './DemoVideo'

export default function LandingHero() {
  return (
    <section className="landing-hero">
      <div className="landing-hero__bg" />
      <div className="landing-container landing-hero__content">
        <h1 className="landing-hero__title">
          Платформа для продюсеров<br />запусков на базе AI
        </h1>
        <p className="landing-hero__subtitle">
          Анализ экспертов, генерация контента, работа с возражениями
          и база знаний&nbsp;&mdash; всё в одном месте
        </p>
        <div className="landing-hero__actions">
          <Link to="/register" className="landing-btn landing-btn--solid landing-btn--lg">
            Начать бесплатно
          </Link>
          <button
            className="landing-btn landing-btn--ghost landing-btn--lg"
            onClick={() => document.getElementById('features')?.scrollIntoView({ behavior: 'smooth' })}
          >
            Узнать больше
          </button>
        </div>
        <div className="landing-hero__video">
          <DemoVideo
            src="/videos/hero-overview.mp4"
            title="Обзор платформы Launches UI"
            poster="/videos/posters/hero-overview.jpg"
          />
        </div>
      </div>
    </section>
  )
}
