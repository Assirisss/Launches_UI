import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import WeeklyCalendar from './WeeklyCalendar';
import TodoList from './TodoList';
import ContentPlan2 from './ContentPlan2';
import AudienceAnalysis from './AudienceAnalysis';
import PostWriter from './PostWriter';
import './ExpertWorkspace.css';

export default function ExpertWorkspace() {
  const [activeView, setActiveView] = useState(null);

  if (activeView === 'contentPlan') {
    return (
      <div className="expert-workspace-wrapper">
        <div style={{ padding: '20px 20px 0' }}>
          <button
            className="workspace-back-btn"
            onClick={() => setActiveView(null)}
          >
            ← Рабочий стол
          </button>
        </div>
        <ContentPlan2 />
      </div>
    );
  }

  if (activeView === 'custdev') {
    return (
      <div className="expert-workspace-wrapper">
        <div style={{ padding: '20px 20px 0' }}>
          <button
            className="workspace-back-btn"
            onClick={() => setActiveView(null)}
          >
            ← Рабочий стол
          </button>
        </div>
        <AudienceAnalysis />
      </div>
    );
  }

  if (activeView === 'postWriter') {
    return (
      <div className="expert-workspace-wrapper">
        <div style={{ padding: '20px 20px 0' }}>
          <button
            className="workspace-back-btn"
            onClick={() => setActiveView(null)}
          >
            ← Рабочий стол
          </button>
        </div>
        <PostWriter />
      </div>
    );
  }

  return (
    <div className="workspace">
      <div className="workspace-left">
        <WeeklyCalendar />
        <TodoList />
      </div>
      <div className="workspace-right">
        <div className="workspace-cards">
          <Link to="/knowledge" className="workspace-card workspace-card--knowledge">
            <span className="workspace-card__icon">📚</span>
            <span className="workspace-card__title">База знаний</span>
            <span className="workspace-card__desc">Граф знаний и документы</span>
          </Link>
          <button
            className="workspace-card workspace-card--content"
            onClick={() => setActiveView('contentPlan')}
          >
            <span className="workspace-card__icon">📅</span>
            <span className="workspace-card__title">Контент план</span>
            <span className="workspace-card__desc">Планирование публикаций</span>
          </button>
          <button
            className="workspace-card workspace-card--custdev"
            onClick={() => setActiveView('custdev')}
          >
            <span className="workspace-card__icon">👥</span>
            <span className="workspace-card__title">Custdev</span>
            <span className="workspace-card__desc">Анализ аудитории</span>
          </button>
          <button
            className="workspace-card workspace-card--post"
            onClick={() => setActiveView('postWriter')}
          >
            <span className="workspace-card__icon">✍️</span>
            <span className="workspace-card__title">Написание поста</span>
            <span className="workspace-card__desc">Генерация постов с ИИ</span>
          </button>
          <Link to="/telegram-bot" className="workspace-card workspace-card--telegram">
            <span className="workspace-card__icon">🤖</span>
            <span className="workspace-card__title">Telegram Бот</span>
            <span className="workspace-card__desc">Настройка опросных ботов</span>
          </Link>
        </div>
      </div>
    </div>
  );
}
