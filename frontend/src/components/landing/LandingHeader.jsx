import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'

export default function LandingHeader() {
  const [scrolled, setScrolled] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 80)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const scrollTo = (id) => {
    setMobileOpen(false)
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })
  }

  return (
    <header className={`landing-header${scrolled ? ' scrolled' : ''}`}>
      <div className="landing-header__inner">
        <div className="landing-header__logo">
          <div className="logo-icon"></div>
          <span className="logo-text">Launches UI</span>
        </div>

        <nav className={`landing-header__nav${mobileOpen ? ' open' : ''}`}>
          <button className="landing-header__nav-link" onClick={() => scrollTo('experts')}>Поиск эксперта</button>
          <button className="landing-header__nav-link" onClick={() => scrollTo('workspace')}>Рабочий стол</button>
          <button className="landing-header__nav-link" onClick={() => scrollTo('tools')}>Инструменты</button>
          <button className="landing-header__nav-link" onClick={() => scrollTo('pricing')}>Цены</button>

          {/* CTA inside mobile overlay */}
          <div className="landing-header__mobile-cta">
            <Link to="/login" className="landing-btn landing-btn--ghost landing-btn--block" onClick={() => setMobileOpen(false)}>Войти</Link>
            <Link to="/register" className="landing-btn landing-btn--solid landing-btn--block" onClick={() => setMobileOpen(false)}>Начать бесплатно</Link>
          </div>
        </nav>

        <div className="landing-header__actions">
          <Link to="/login" className="landing-btn landing-btn--ghost">Войти</Link>
          <Link to="/register" className="landing-btn landing-btn--solid">Начать бесплатно</Link>
        </div>

        <button
          className={`landing-header__burger${mobileOpen ? ' open' : ''}`}
          onClick={() => setMobileOpen(!mobileOpen)}
          aria-label="Menu"
        >
          <span /><span /><span />
        </button>
      </div>
    </header>
  )
}
