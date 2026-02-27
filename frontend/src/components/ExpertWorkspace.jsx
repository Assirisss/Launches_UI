import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import WeeklyCalendar from './WeeklyCalendar';
import TodoList from './TodoList';
import ContentPlan2 from './ContentPlan2';
import AudienceAnalysis from './AudienceAnalysis';
import PostWriter from './PostWriter';
import Economics from './Economics';
import { funnelAPI } from '../api/funnelAPI';
import { audienceAPI } from '../api/audienceAPI';
import { contentPlanAPI } from '../api/contentPlanAPI';
import { telegramBotAPI } from '../api/telegramBot';
import axiosInstance from '../api/axiosInstance';
import './ExpertWorkspace.css';

export default function ExpertWorkspace() {
  const [activeView, setActiveView] = useState(null);

  const [econStats, setEconStats] = useState(null);
  const [econLoading, setEconLoading] = useState(true);
  const [custdevData, setCustdevData] = useState(null);
  const [custdevLoading, setCustdevLoading] = useState(true);
  const [kbStats, setKbStats] = useState(null);
  const [kbLoading, setKbLoading] = useState(true);
  const [cpStats, setCpStats] = useState(null);
  const [cpLoading, setCpLoading] = useState(true);
  const [tgStats, setTgStats] = useState(null);
  const [tgLoading, setTgLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const stats = await funnelAPI.getStats();
        if (!cancelled) setEconStats(stats);
      } catch { /* ignore */ }
      if (!cancelled) setEconLoading(false);
    })();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [subs, tmpl] = await Promise.allSettled([
          audienceAPI.getSubscribers(),
          audienceAPI.getTemplate(),
        ]);
        if (!cancelled) {
          const subscribers = subs.status === 'fulfilled' ? subs.value : [];
          const template = tmpl.status === 'fulfilled' ? tmpl.value : null;
          setCustdevData({ subscribers, template });
        }
      } catch { /* ignore */ }
      if (!cancelled) setCustdevLoading(false);
    })();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await axiosInstance.get('/api/v1/books/list');
        if (!cancelled) setKbStats(res.data);
      } catch { /* ignore */ }
      if (!cancelled) setKbLoading(false);
    })();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const posts = await contentPlanAPI.getPosts();
        if (!cancelled) setCpStats(posts);
      } catch { /* ignore */ }
      if (!cancelled) setCpLoading(false);
    })();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const stats = await telegramBotAPI.getResponseStats();
        if (!cancelled) setTgStats(stats);
      } catch { /* ignore */ }
      if (!cancelled) setTgLoading(false);
    })();
    return () => { cancelled = true; };
  }, []);

  if (activeView === 'contentPlan') {
    return (
      <div className="expert-workspace-wrapper cp2-fullscreen">
        <div style={{ padding: '10px 24px 0' }}>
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

  if (activeView === 'economics') {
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
        <Economics />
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
          <button
            className="workspace-card workspace-card--content"
            onClick={() => setActiveView('contentPlan')}
          >
            <div className="workspace-card__header">
              <span>📅</span> Контент план
            </div>
            {cpLoading ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__skeleton" />
                <div className="workspace-card__skeleton" />
              </div>
            ) : cpStats?.length ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__metric">
                  <span className="metric-value metric-value--accent">
                    {(() => {
                      const n = new Date();
                      const ts = `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}-${String(n.getDate()).padStart(2, '0')}`;
                      return cpStats.filter(p => p.publish_date && p.publish_date >= ts).length;
                    })()}
                  </span>
                  <span className="metric-label">Будущих</span>
                </div>
                <div className="workspace-card__metric">
                  <span className="metric-value">
                    {(() => {
                      const n = new Date();
                      const ts = `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}-${String(n.getDate()).padStart(2, '0')}`;
                      const w = new Date(n);
                      w.setDate(w.getDate() + 7);
                      const ws = `${w.getFullYear()}-${String(w.getMonth() + 1).padStart(2, '0')}-${String(w.getDate()).padStart(2, '0')}`;
                      return cpStats.filter(p => p.publish_date && p.publish_date >= ts && p.publish_date <= ws).length;
                    })()}
                  </span>
                  <span className="metric-label">На неделю</span>
                </div>
              </div>
            ) : (
              <div className="workspace-card__empty">Нет данных</div>
            )}
          </button>

          <button
            className="workspace-card workspace-card--economics"
            onClick={() => setActiveView('economics')}
          >
            <div className="workspace-card__header">
              <span>💰</span> Экономика
            </div>
            {econLoading ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__skeleton" />
                <div className="workspace-card__skeleton" />
                <div className="workspace-card__skeleton" />
              </div>
            ) : econStats ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__metric">
                  <span className="metric-value">{econStats.total_leads ?? 0}</span>
                  <span className="metric-label">Лидов</span>
                </div>
                <div className="workspace-card__metric">
                  <span className="metric-value">{econStats.total_purchased ?? 0}</span>
                  <span className="metric-label">Покупок</span>
                </div>
                <div className="workspace-card__metric">
                  <span className="metric-value metric-value--accent">{econStats.conversion_rate ?? 0}%</span>
                  <span className="metric-label">Конверсия</span>
                </div>
              </div>
            ) : (
              <div className="workspace-card__empty">Нет данных</div>
            )}
          </button>

          <button
            className="workspace-card workspace-card--custdev"
            onClick={() => setActiveView('custdev')}
          >
            <div className="workspace-card__header">
              <span>👥</span> Custdev
            </div>
            {custdevLoading ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__skeleton" />
                <div className="workspace-card__skeleton" />
              </div>
            ) : custdevData ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__metric">
                  <span className="metric-value">{custdevData.subscribers.length}</span>
                  <span className="metric-label">Участников</span>
                </div>
                <div className="workspace-card__metric">
                  <span className="metric-value metric-value--accent">
                    {custdevData.subscribers.filter(s => s.has_answers).length}
                  </span>
                  <span className="metric-label">Анкет</span>
                </div>
              </div>
            ) : (
              <div className="workspace-card__empty">Нет данных</div>
            )}
          </button>

          <Link to="/telegram-bot" className="workspace-card workspace-card--telegram">
            <div className="workspace-card__header">
              <span>🤖</span> Telegram Бот
            </div>
            {tgLoading ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__skeleton" />
                <div className="workspace-card__skeleton" />
              </div>
            ) : tgStats ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__metric">
                  <span className="metric-value metric-value--accent">{tgStats.total_responses ?? 0}</span>
                  <span className="metric-label">Ответов</span>
                </div>
                <div className="workspace-card__metric">
                  <span className="metric-value">{tgStats.completion_rate ?? 0}%</span>
                  <span className="metric-label">Завершено</span>
                </div>
              </div>
            ) : (
              <div className="workspace-card__empty">Нет данных</div>
            )}
          </Link>

          <button
            className="workspace-card workspace-card--post"
            onClick={() => setActiveView('postWriter')}
          >
            <div className="workspace-card__header">
              <span>✍️</span> Написание поста
            </div>
            <div className="workspace-card__desc">Генерация постов с ИИ</div>
          </button>

          <Link to="/knowledge" className="workspace-card workspace-card--knowledge">
            <div className="workspace-card__header">
              <span>📚</span> База знаний
            </div>
            {kbLoading ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__skeleton" />
                <div className="workspace-card__skeleton" />
              </div>
            ) : kbStats?.books?.length ? (
              <div className="workspace-card__metrics">
                <div className="workspace-card__metric">
                  <span className="metric-value metric-value--accent">{kbStats.books.length}</span>
                  <span className="metric-label">Документов</span>
                </div>
                <div className="workspace-card__metric">
                  <span className="metric-value">{kbStats.books.reduce((s, b) => s + (b.chunks_count || 0), 0)}</span>
                  <span className="metric-label">Чанков</span>
                </div>
              </div>
            ) : (
              <div className="workspace-card__empty">Нет данных</div>
            )}
          </Link>
        </div>
      </div>
    </div>
  );
}
