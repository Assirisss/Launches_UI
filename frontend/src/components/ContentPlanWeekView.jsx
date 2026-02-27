import React, { useState, useMemo } from 'react';

function ContentPlanWeekView({ posts, onEdit, onUpdatePost, onCreatePost }) {
  const [weekOffset, setWeekOffset] = useState(0);
  const [draggedPost, setDraggedPost] = useState(null);
  const [dragOverDate, setDragOverDate] = useState(null);

  const weekDayNames = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

  const monthNames = [
    'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
    'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'
  ];

  // Get the Monday of the current week + offset
  const weekDays = useMemo(() => {
    const today = new Date();
    const dayOfWeek = today.getDay();
    const mondayOffset = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;

    const monday = new Date(today);
    monday.setDate(today.getDate() + mondayOffset + weekOffset * 7);

    const days = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(monday);
      d.setDate(monday.getDate() + i);
      const dateKey = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
      days.push({ date: d, dateKey, dayName: weekDayNames[i], day: d.getDate() });
    }
    return days;
  }, [weekOffset]);

  // Group posts by date
  const postsByDate = useMemo(() => {
    const grouped = {};
    posts.forEach((post) => {
      const key = post.publish_date;
      if (!grouped[key]) grouped[key] = [];
      grouped[key].push(post);
    });
    return grouped;
  }, [posts]);

  const todayKey = (() => { const n = new Date(); return `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}-${String(n.getDate()).padStart(2, '0')}`; })();

  // Week title
  const weekTitle = useMemo(() => {
    if (weekDays.length === 0) return '';
    const first = weekDays[0].date;
    const last = weekDays[6].date;
    const fDay = first.getDate();
    const lDay = last.getDate();
    const fMonth = monthNames[first.getMonth()];
    const lMonth = monthNames[last.getMonth()];

    if (first.getMonth() === last.getMonth()) {
      return `${fDay} – ${lDay} ${fMonth}`;
    }
    return `${fDay} ${fMonth} – ${lDay} ${lMonth}`;
  }, [weekDays]);

  const goToToday = () => setWeekOffset(0);
  const goPrev = () => setWeekOffset((o) => o - 1);
  const goNext = () => setWeekOffset((o) => o + 1);

  // Drag handlers
  const handleDragStart = (e, post) => {
    setDraggedPost(post);
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/html', post.id);
    e.currentTarget.style.opacity = '0.5';
  };

  const handleDragEnd = (e) => {
    e.currentTarget.style.opacity = '1';
    setDraggedPost(null);
    setDragOverDate(null);
  };

  const handleDragOver = (e, dateKey) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    setDragOverDate(dateKey);
  };

  const handleDragLeave = (e) => {
    if (!e.currentTarget.contains(e.relatedTarget)) {
      setDragOverDate(null);
    }
  };

  const handleDrop = async (e, targetDateKey) => {
    e.preventDefault();
    setDragOverDate(null);
    if (!draggedPost || !onUpdatePost) return;
    if (draggedPost.publish_date === targetDateKey) return;

    const updateData = {
      title: draggedPost.title,
      text: draggedPost.text,
      publish_date: targetDateKey,
      parent_post_id: draggedPost.parent_post_id || null,
    };

    try {
      await onUpdatePost(draggedPost.id, updateData);
    } catch (err) {
      console.error('Error updating post date:', err);
    }
  };

  const handleDayClick = (e, dateKey) => {
    if (e.target.closest('.cp2-week-post-card')) return;
    if (onCreatePost) onCreatePost(dateKey);
  };

  return (
    <div className="cp2-week-view">
      <div className="cp2-week-header">
        <button className="cp2-week-nav-btn" onClick={goPrev}>
          ← Назад
        </button>
        <button className="cp2-week-today-btn" onClick={goToToday}>
          Сегодня
        </button>
        <h3 className="cp2-week-title">{weekTitle}</h3>
        <button className="cp2-week-nav-btn" onClick={goNext}>
          Вперёд →
        </button>
      </div>

      <div className="cp2-week-grid">
        {weekDays.map(({ dateKey, dayName, day }) => {
          const dayPosts = postsByDate[dateKey] || [];
          const isToday = dateKey === todayKey;

          return (
            <div
              key={dateKey}
              className={`cp2-week-day-col ${isToday ? 'today' : ''} ${dragOverDate === dateKey ? 'drag-over' : ''}`}
              onDragOver={(e) => handleDragOver(e, dateKey)}
              onDragLeave={handleDragLeave}
              onDrop={(e) => handleDrop(e, dateKey)}
            >
              <div className="cp2-week-day-header">
                <div className="cp2-week-day-name">{dayName}</div>
                <div className="cp2-week-day-number">{day}</div>
              </div>
              <div
                className="cp2-week-day-posts"
                onClick={(e) => handleDayClick(e, dateKey)}
              >
                {dayPosts.map((post) => (
                  <div
                    key={post.id}
                    className="cp2-week-post-card"
                    draggable
                    onDragStart={(e) => handleDragStart(e, post)}
                    onDragEnd={handleDragEnd}
                    onClick={(e) => {
                      e.stopPropagation();
                      onEdit && onEdit(post);
                    }}
                    title={post.title}
                  >
                    <div className="cp2-week-post-title">{post.title}</div>
                    {post.text && (
                      <div className="cp2-week-post-text">
                        {post.text.length > 80 ? post.text.substring(0, 80) + '...' : post.text}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default ContentPlanWeekView;
