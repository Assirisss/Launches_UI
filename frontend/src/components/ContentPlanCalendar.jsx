import React, { useState, useMemo } from 'react';
import './ContentPlan.css';

function ContentPlanCalendar({ posts, onEdit, onDelete, onUpdatePost, onCreatePost }) {
  const [currentDate, setCurrentDate] = useState(new Date());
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

  // Calculate date range: previous week + current week + next 3 weeks = 5 weeks total
  const calendarDays = useMemo(() => {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    
    // Start from 7 days ago (previous week)
    const startDate = new Date(today);
    startDate.setDate(today.getDate() - 7);
    
    // Get the day of week for the start date (0 = Sunday, 6 = Saturday)
    const startDayOfWeek = startDate.getDay();
    
    // Adjust start date to the beginning of the week (Sunday)
    const weekStart = new Date(startDate);
    weekStart.setDate(startDate.getDate() - startDayOfWeek);
    
    const days = [];
    const currentDate = new Date(weekStart);
    
    // Generate 5 weeks (35 days)
    for (let i = 0; i < 35; i++) {
      const dateKey = currentDate.toISOString().split('T')[0];
      days.push({
        day: currentDate.getDate(),
        date: new Date(currentDate),
        dateKey,
        posts: postsByDate[dateKey] || []
      });
      currentDate.setDate(currentDate.getDate() + 1);
    }
    
    return days;
  }, [postsByDate, currentDate]);

  const goToToday = () => {
    setCurrentDate(new Date());
  };

  const weekDays = ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'];
  
  // Get display month/year from today
  const today = new Date();
  const displayMonth = today.getMonth();
  const displayYear = today.getFullYear();
  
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
        <h3 className="calendar-month-year">
          {monthNames[displayMonth]} {displayYear}
        </h3>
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
          const { day, dateKey, posts: dayPosts } = dayData;
          const isToday = dateKey === new Date().toISOString().split('T')[0];
          const isEmpty = dayPosts.length === 0;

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
              className={`calendar-day ${isToday ? 'today' : ''} ${dayPosts.length > 0 ? 'has-posts' : ''} ${dragOverDate === dateKey ? 'drag-over' : ''} ${isEmpty ? 'empty-day' : ''}`}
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


