import React from 'react'
import { Link } from 'react-router-dom'

const plans = [
  {
    name: 'Бесплатный',
    price: '0',
    period: 'мес',
    features: [
      'Базовые AI-инструменты',
      '1 эксперт',
      'Библиотека знаний',
    ],
    cta: 'Начать бесплатно',
    to: '/register',
    highlighted: false,
  },
  {
    name: 'Pro',
    price: 'Скоро',
    period: null,
    badge: 'Популярный',
    features: [
      'Всё из Бесплатного +',
      'Безлимитные эксперты',
      'Telegram боты',
      'Авто-поиск каналов',
    ],
    cta: 'Скоро',
    to: null,
    highlighted: true,
  },
  {
    name: 'Бизнес',
    price: 'По запросу',
    period: null,
    features: [
      'Всё из Pro +',
      'Кастомные интеграции',
      'Персональный менеджер',
      'Приоритетная поддержка',
    ],
    cta: 'Связаться',
    to: null,
    highlighted: false,
  },
]

export default function LandingPricing() {
  return (
    <section className="landing-section landing-section--alt" id="pricing" data-reveal>
      <div className="landing-container">
        <h2 className="landing-section__heading">Тарифы</h2>
        <p className="landing-section__sub">Начните бесплатно, масштабируйтесь по мере роста</p>

        <div className="landing-pricing-grid">
          {plans.map((plan, i) => (
            <div
              className={`landing-pricing-card${plan.highlighted ? ' landing-pricing-card--highlight' : ''}`}
              key={plan.name}
              style={{ '--i': i }}
            >
              {plan.badge && <span className="landing-pricing-card__badge">{plan.badge}</span>}
              <h3 className="landing-pricing-card__name">{plan.name}</h3>
              <div className="landing-pricing-card__price">
                {plan.period ? (
                  <>
                    <span className="landing-pricing-card__amount">{plan.price}&#8381;</span>
                    <span className="landing-pricing-card__period">/{plan.period}</span>
                  </>
                ) : (
                  <span className="landing-pricing-card__amount landing-pricing-card__amount--text">{plan.price}</span>
                )}
              </div>
              <ul className="landing-pricing-card__features">
                {plan.features.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
              {plan.to ? (
                <Link to={plan.to} className="landing-btn landing-btn--solid landing-btn--block">{plan.cta}</Link>
              ) : (
                <button className="landing-btn landing-btn--ghost landing-btn--block" disabled={plan.price === 'Скоро'}>
                  {plan.cta}
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
