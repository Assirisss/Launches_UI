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
  return date.toISOString().slice(0, 10);
}

function formatWeekRange(monday) {
  const sunday = addDays(monday, 6);
  const sameMonth = monday.getMonth() === sunday.getMonth();
  if (sameMonth) {
    return `${monday.getDate()}–${sunday.getDate()} ${MONTHS_RU[monday.getMonth()]} ${monday.getFullYear()}`;
  }
  return `${monday.getDate()} ${MONTHS_RU[monday.getMonth()]} – ${sunday.getDate()} ${MONTHS_RU[sunday.getMonth()]} ${sunday.getFullYear()}`;
}

const initialModal = { open: false, date: null, post: null };

export default function WeeklyCalendar() {
  const [weekStart, setWeekStart] = useState(() => getMonday(new Date()));
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modal, setModal] = useState(initialModal);
  const [form, setForm] = useState({ title: '', text: '' });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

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

  const openCreateModal = (date) => {
    setForm({ title: '', text: '' });
    setError('');
    setModal({ open: true, date, post: null });
  };

  const openEditModal = (post, e) => {
    e.stopPropagation();
    setForm({ title: post.title, text: post.text });
    setError('');
    setModal({ open: true, date: post.publish_date, post });
  };

  const closeModal = () => {
    setModal(initialModal);
    setError('');
  };

  const handleSave = async () => {
    if (!form.title.trim()) { setError('Введите заголовок'); return; }
    if (!form.text.trim()) { setError('Введите текст'); return; }
    setSaving(true);
    try {
      if (modal.post) {
        await contentPlanAPI.updatePost(modal.post.id, {
          title: form.title.trim(),
          text: form.text.trim(),
        });
      } else {
        await contentPlanAPI.createPost({
          title: form.title.trim(),
          text: form.text.trim(),
          publish_date: toDateStr(modal.date),
        });
      }
      await loadPosts();
      closeModal();
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка сохранения');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!modal.post) return;
    setSaving(true);
    try {
      await contentPlanAPI.deletePost(modal.post.id);
      await loadPosts();
      closeModal();
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка удаления');
    } finally {
      setSaving(false);
    }
  };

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
              onClick={() => openCreateModal(day)}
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
                        onClick={e => openEditModal(post, e)}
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

      {/* Modal */}
      {modal.open && (
        <div className="wc-modal-overlay" onClick={closeModal}>
          <div className="wc-modal" onClick={e => e.stopPropagation()}>
            <div className="wc-modal-header">
              <h3>{modal.post ? 'Редактировать пост' : `Новый пост — ${typeof modal.date === 'string' ? modal.date : toDateStr(modal.date)}`}</h3>
              <button className="wc-modal-close" onClick={closeModal}>×</button>
            </div>
            <div className="wc-modal-body">
              <input
                className="wc-input"
                placeholder="Заголовок"
                value={form.title}
                onChange={e => setForm(f => ({ ...f, title: e.target.value }))}
                autoFocus
              />
              <textarea
                className="wc-textarea"
                placeholder="Текст поста"
                value={form.text}
                onChange={e => setForm(f => ({ ...f, text: e.target.value }))}
                rows={5}
              />
              {error && <div className="wc-error">{error}</div>}
            </div>
            <div className="wc-modal-footer">
              {modal.post && (
                <button className="wc-btn wc-btn--danger" onClick={handleDelete} disabled={saving}>
                  Удалить
                </button>
              )}
              <div style={{ flex: 1 }} />
              <button className="wc-btn wc-btn--secondary" onClick={closeModal} disabled={saving}>
                Отмена
              </button>
              <button className="wc-btn wc-btn--primary" onClick={handleSave} disabled={saving}>
                {saving ? '...' : modal.post ? 'Сохранить' : 'Создать'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
