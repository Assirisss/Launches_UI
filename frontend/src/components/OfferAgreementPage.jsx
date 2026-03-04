import React from 'react';
import { Link } from 'react-router-dom';
import './LegalPages.css';

function OfferAgreementPage() {
  return (
    <div className="legal-page">
      <div className="legal-container">
        <div className="legal-header">
          <Link to="/" className="legal-back-link">← На главную</Link>
          <h1>Договор оферты</h1>
          <p className="legal-date">Дата последнего обновления: 1 марта 2026 г.</p>
        </div>

        <div className="legal-content">
          <section className="legal-section">
            <h2>1. Общие положения</h2>
            <p>
              Настоящий документ является официальным предложением (публичной офертой) сервиса Launches UI
              (далее — «Сервис») и содержит все существенные условия предоставления доступа к платформе
              и оказания услуг.
            </p>
            <p>
              Совершая акцепт настоящей оферты, Пользователь подтверждает, что полностью ознакомлен
              с условиями оферты и принимает их в полном объёме.
            </p>
          </section>

          <section className="legal-section">
            <h2>2. Предмет оферты</h2>
            <p>
              Сервис предоставляет Пользователю доступ к AI-платформе для продюсеров запусков,
              включая инструменты анализа экспертов, генерации контента, управления документами
              и базой знаний.
            </p>
          </section>

          <section className="legal-section">
            <h2>3. Условия использования</h2>
            <p>
              Содержимое данного раздела будет дополнено. Пожалуйста, свяжитесь с администрацией
              сервиса для получения актуальной информации об условиях использования.
            </p>
          </section>

          <section className="legal-section">
            <h2>4. Стоимость и порядок оплаты</h2>
            <p>
              Содержимое данного раздела будет дополнено. Актуальные тарифы размещены на странице
              с ценами на сайте Сервиса.
            </p>
          </section>

          <section className="legal-section">
            <h2>5. Ответственность сторон</h2>
            <p>
              Содержимое данного раздела будет дополнено.
            </p>
          </section>

          <section className="legal-section">
            <h2>6. Порядок разрешения споров</h2>
            <p>
              Содержимое данного раздела будет дополнено.
            </p>
          </section>

          <section className="legal-section">
            <h2>7. Контактная информация</h2>
            <p>
              По вопросам, связанным с исполнением условий настоящей оферты, Пользователь может
              обратиться в службу поддержки Сервиса.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}

export default OfferAgreementPage;
