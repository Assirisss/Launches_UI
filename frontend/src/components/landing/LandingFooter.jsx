import React from 'react'

const cols = [
  {
    title: 'Продукт',
    links: ['Возможности', 'Инструменты', 'Цены'],
  },
  {
    title: 'Компания',
    links: ['О нас', 'Блог', 'Карьера'],
  },
  {
    title: 'Поддержка',
    links: ['Документация', 'Обратная связь', 'Статус'],
  },
]

export default function LandingFooter() {
  return (
    <footer className="landing-footer">
      <div className="landing-container">
        <div className="landing-footer__grid">
          <div className="landing-footer__brand">
            <div className="landing-footer__logo">
              <div className="logo-icon"></div>
              <span className="logo-text">Launches UI</span>
            </div>
            <p className="landing-footer__tagline">AI-платформа для продюсеров запусков</p>
          </div>

          {cols.map((col) => (
            <div className="landing-footer__col" key={col.title}>
              <h4>{col.title}</h4>
              <ul>
                {col.links.map((l) => (
                  <li key={l}><a href="#">{l}</a></li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="landing-footer__bottom">
          <span>&copy; {new Date().getFullYear()} Launches UI. Все права защищены.</span>
          <div className="landing-footer__legal">
            <a href="/offer" target="_blank" rel="noopener noreferrer">Оферта</a>
            <span className="landing-footer__legal-sep">|</span>
            <a href="/privacy" target="_blank" rel="noopener noreferrer">Конфиденциальность</a>
          </div>
        </div>
      </div>
    </footer>
  )
}
