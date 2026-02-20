import React from 'react'
import { Link } from 'react-router-dom'

export default function LandingCTA() {
  return (
    <section className="landing-cta" data-reveal>
      <div className="landing-cta__glow" />
      <div className="landing-container landing-cta__inner">
        <h2 className="landing-cta__title">Готовы создать успешный запуск?</h2>
        <p className="landing-cta__subtitle">
          Присоединяйтесь к продюсерам, которые уже используют AI для своих запусков
        </p>
        <Link to="/register" className="landing-btn landing-btn--solid landing-btn--lg">
          Начать бесплатно
        </Link>
      </div>
    </section>
  )
}
