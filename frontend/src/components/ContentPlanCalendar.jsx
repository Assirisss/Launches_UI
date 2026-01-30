import React, { useState, useMemo } from 'react';
import './ContentPlan.css';

function ContentPlanCalendar({ posts, onEdit, onDelete, onUpdatePost, onCreatePost }) {
  const [currentMonth, setCurrentMonth] = useState(new Date().getMonth());
  const [currentYear, setCurrentYear] = useState(new Date().getFullYear());
  const [draggedPost, setDraggedPost] = useState(null);
  const [dragOverDate, setDragOverDate] = useState(null);

  // Group posts by date
  const postsByDate = useMemo(() => {
    const grouped = {};
    posts.forEach(post => {
      const dateKey = post.publish_date;
      if (!grouped[dateKey]) {
        grouped[dateKey] = [];
      }
      grouped[dateKey].push(post);
    });
    return grouped;
  }, [posts]);

  // Generate calendar days for the current month
  const calendarDays = useMemo(() => {
    const firstDay = new Date(currentYear, currentMonth, 1);
    const lastDay = new Date(currentYear, currentMonth + 1, 0);
    
    // Get the day of week for the first day (0 = Sunday, 6 = Saturday)
    let firstDayOfWeek = firstDay.getDay();
    // Convert Sunday (0) to 7, so Monday becomes 0
    firstDayOfWeek = firstDayOfWeek === 0 ? 6 : firstDayOfWeek - 1;
    
    // Start from the beginning of the week containing the first day (Monday)
    const calendarStart = new Date(firstDay);
    calendarStart.setDate(firstDay.getDate() - firstDayOfWeek);
    
    // Calculate how many weeks we need (to fill the grid)
    const totalDays = 42; // 6 weeks max
    
    const days = [];
    const currentDate = new Date(calendarStart);
    
    for (let i = 0; i < totalDays; i++) {
      const dateKey = currentDate.toISOString().split('T')[0];
      days.push({
        day: currentDate.getDate(),
        date: new Date(currentDate),
        dateKey,
        month: currentDate.getMonth(),
        year: currentDate.getFullYear(),
        posts: postsByDate[dateKey] || []
      });
      currentDate.setDate(currentDate.getDate() + 1);
    }
    
    return days;
  }, [postsByDate, currentMonth, currentYear]);

  const goToToday = () => {
    const today = new Date();
    setCurrentMonth(today.getMonth());
    setCurrentYear(today.getFullYear());
  };

  const goToPreviousMonth = () => {
    if (currentMonth === 0) {
      setCurrentMonth(11);
      setCurrentYear(currentYear - 1);
    } else {
      setCurrentMonth(currentMonth - 1);
    }
  };

  const goToNextMonth = () => {
    if (currentMonth === 11) {
      setCurrentMonth(0);
      setCurrentYear(currentYear + 1);
    } else {
      setCurrentMonth(currentMonth + 1);
    }
  };

  const weekDays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

  // Get display month/year from current state
  const displayMonth = currentMonth;
  const displayYear = currentYear;

  const monthNames = [
    'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
    'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'
  ];

  const formatDateKey = (dateKey) => {
    const date = new Date(dateKey);
    return date.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' });
  };

  const handleDragStart = (e, post) => {
    setDraggedPost(post);
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/html', post.id);
    // Make the dragged element semi-transparent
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
    // Only clear dragOverDate if we're leaving the calendar day area
    if (!e.currentTarget.contains(e.relatedTarget)) {
      setDragOverDate(null);
    }
  };

  const handleDrop = async (e, targetDateKey) => {
    e.preventDefault();
    setDragOverDate(null);

    if (!draggedPost || !onUpdatePost) {
      return;
    }

    // Don't update if dropped on the same date
    if (draggedPost.publish_date === targetDateKey) {
      return;
    }

    // Update the post's publish_date
    const updateData = {
      title: draggedPost.title,
      text: draggedPost.text,
      publish_date: targetDateKey,
      parent_post_id: draggedPost.parent_post_id || null
    };

    try {
      await onUpdatePost(draggedPost.id, updateData);
    } catch (error) {
      console.error('Error updating post date:', error);
    }
  };

  if (posts.length === 0) {
    return (
      <div className="content-plan-empty">
        <p>Нет постов. Добавьте первый пост, чтобы начать работу с контент-планом.</p>
      </div>
    );
  }

  return (
    <div className="content-plan-calendar">
      <div className="calendar-header">
        <button className="calendar-nav-btn" onClick={goToPreviousMonth}>
          ← Назад
        </button>
        <h3 className="calendar-month-year">
          {monthNames[displayMonth]} {displayYear}
        </h3>
        <button className="calendar-nav-btn" onClick={goToNextMonth}>
          Вперед →
        </button>
      </div>
      <div className="calendar-today-btn-container">
        <button className="calendar-today-btn" onClick={goToToday}>
          Сегодня
        </button>
      </div>

      <div className="calendar-grid">
        {/* Week day headers */}
        {weekDays.map(day => (
          <div key={day} className="calendar-weekday">
            {day}
          </div>
        ))}

        {/* Calendar days */}
        {calendarDays.map((dayData, index) => {
          const { day, dateKey, month: dayMonth, posts: dayPosts } = dayData;
          const isToday = dateKey === new Date().toISOString().split('T')[0];
          const isEmpty = dayPosts.length === 0;
          const isCurrentMonth = dayMonth === currentMonth;

          const handleDayClick = (e) => {
            // Only handle click on empty day if clicking on the day itself, not on posts
            if (isEmpty && e.target.closest('.calendar-day') && !e.target.closest('.calendar-post-card')) {
              if (onCreatePost) {
                onCreatePost(dateKey);
              }
            }
          };

          return (
            <div
              key={dateKey}
              className={`calendar-day ${isToday ? 'today' : ''} ${dayPosts.length > 0 ? 'has-posts' : ''} ${dragOverDate === dateKey ? 'drag-over' : ''} ${isEmpty ? 'empty-day' : ''} ${!isCurrentMonth ? 'other-month' : ''}`}
              onDragOver={(e) => handleDragOver(e, dateKey)}
              onDragLeave={handleDragLeave}
              onDrop={(e) => handleDrop(e, dateKey)}
              onClick={handleDayClick}
            >
              <div className="calendar-day-number">{day}</div>
              {dayPosts.length > 0 && (
                <div className="calendar-day-posts">
                  {dayPosts.map(post => (
                    <div
                      key={post.id}
                      className="calendar-post-card"
                      draggable
                      onDragStart={(e) => handleDragStart(e, post)}
                      onDragEnd={handleDragEnd}
                      onClick={() => onEdit && onEdit(post)}
                      title={`${post.title}\n${post.text.substring(0, 50)}...`}
                    >
                      <div className="calendar-post-title">{post.title}</div>
                      <div className="calendar-post-actions">
                        <button
                          className="calendar-post-delete"
                          onClick={(e) => {
                            e.stopPropagation();
                            if (window.confirm('Удалить этот пост?')) {
                              onDelete && onDelete(post.id);
                            }
                          }}
                          title="Удалить"
                        >
                          🗑️
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default ContentPlanCalendar;

