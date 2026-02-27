import React, { useState, useEffect, useCallback } from 'react';
import { contentPlanAPI } from '../api/contentPlanAPI';

const DAYS_RU = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
const MONTHS_RU = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
  'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];

function getMonday(date) {
  const d = new Date(date);
  const day = d.getDay();
  const diff = (day === 0 ? -6 : 1 - day);
  d.setDate(d.getDate() + diff);
  d.setHours(0, 0, 0, 0);
  return d;
}

function addDays(date, n) {
  const d = new Date(date);
  d.setDate(d.getDate() + n);
  return d;
}

function toDateStr(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function formatWeekRange(monday) {
  const sunday = addDays(monday, 6);
  const sameMonth = monday.getMonth() === sunday.getMonth();
  if (sameMonth) {
    return `${monday.getDate()}–${sunday.getDate()} ${MONTHS_RU[monday.getMonth()]} ${monday.getFullYear()}`;
  }
  return `${monday.getDate()} ${MONTHS_RU[monday.getMonth()]} – ${sunday.getDate()} ${MONTHS_RU[sunday.getMonth()]} ${sunday.getFullYear()}`;
}

export default function WeeklyCalendar() {
  const [weekStart, setWeekStart] = useState(() => getMonday(new Date()));
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadPosts = useCallback(async () => {
    try {
      setLoading(true);
      const data = await contentPlanAPI.getPosts();
      setPosts(data);
    } catch (e) {
      console.error('Failed to load posts', e);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadPosts(); }, [loadPosts]);

  const weekDays = Array.from({ length: 7 }, (_, i) => addDays(weekStart, i));
  const today = toDateStr(new Date());

  const getPostsForDay = (date) => {
    const ds = toDateStr(date);
    return posts.filter(p => p.publish_date === ds);
  };

  const prevWeek = () => setWeekStart(w => addDays(w, -7));
  const nextWeek = () => setWeekStart(w => addDays(w, 7));
  const goToday = () => setWeekStart(getMonday(new Date()));

  return (
    <div className="weekly-calendar">
      {/* Header */}
      <div className="wc-header">
        <button className="wc-nav-btn" onClick={prevWeek}>‹</button>
        <span className="wc-week-label">{formatWeekRange(weekStart)}</span>
        <button className="wc-nav-btn" onClick={nextWeek}>›</button>
        <button className="wc-today-btn" onClick={goToday}>Сегодня</button>
      </div>

      {/* 7-day grid */}
      <div className="wc-grid">
        {weekDays.map((day, i) => {
          const ds = toDateStr(day);
          const dayPosts = getPostsForDay(day);
          const isToday = ds === today;

          return (
            <div
              key={ds}
              className={`wc-day${isToday ? ' wc-day--today' : ''}`}
            >
              <div className="wc-day-header">
                <span className="wc-day-name">{DAYS_RU[i]}</span>
                <span className={`wc-day-num${isToday ? ' wc-day-num--today' : ''}`}>
                  {day.getDate()}
                </span>
              </div>
              <div className="wc-day-posts">
                {loading ? (
                  <div className="wc-skeleton" />
                ) : (
                  <>
                    {dayPosts.slice(0, 2).map(post => (
                      <div
                        key={post.id}
                        className="wc-post-pill"
                        title={post.title}
                      >
                        {post.title}
                      </div>
                    ))}
                    {dayPosts.length > 2 && (
                      <span className="wc-post-more">+{dayPosts.length - 2} ещё</span>
                    )}
                  </>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
