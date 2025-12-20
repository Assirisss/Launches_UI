import React, { useState, useMemo } from 'react';
import './ContentPlan.css';

function DatePicker({ value, onChange, onBlur }) {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedDate, setSelectedDate] = useState(value || '');

  // Group dates for 5 weeks: previous week + current week + next 3 weeks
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
        month: currentDate.getMonth(),
        year: currentDate.getFullYear()
      });
      currentDate.setDate(currentDate.getDate() + 1);
    }
    
    return days;
  }, []);

  const weekDays = ['Вс', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб'];
  const monthNames = [
    'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
    'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'
  ];

  const today = new Date();
  const displayMonth = today.getMonth();
  const displayYear = today.getFullYear();

  const formatDisplayDate = (dateString) => {
    if (!dateString) return '';
    try {
      const date = new Date(dateString);
      if (isNaN(date.getTime())) return '';
      return date.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' });
    } catch (e) {
      return '';
    }
  };

  const handleDateSelect = (dateKey) => {
    setSelectedDate(dateKey);
    if (onChange) {
      // Create a synthetic event object
      const syntheticEvent = {
        target: { value: dateKey }
      };
      onChange(syntheticEvent);
    }
    setIsOpen(false);
  };

  const handleInputClick = () => {
    setIsOpen(true);
  };

  React.useEffect(() => {
    if (value !== selectedDate) {
      setSelectedDate(value || '');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  // Close calendar when clicking outside
  React.useEffect(() => {
    const handleClickOutside = (event) => {
      if (isOpen && !event.target.closest('.date-picker-container')) {
        setIsOpen(false);
        if (onBlur) {
          onBlur();
        }
      }
    };

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => {
        document.removeEventListener('mousedown', handleClickOutside);
      };
    }
  }, [isOpen, onBlur]);

  const todayKey = today.toISOString().split('T')[0];

  return (
    <div className="date-picker-container">
      <input
        type="text"
        value={formatDisplayDate(selectedDate)}
        onClick={handleInputClick}
        placeholder="Выберите дату"
        readOnly
        className="date-picker-input"
      />
      {isOpen && (
        <div className="date-picker-calendar">
          <div className="date-picker-header">
            <h4>{monthNames[displayMonth]} {displayYear}</h4>
          </div>
          <div className="date-picker-grid">
            {weekDays.map(day => (
              <div key={day} className="date-picker-weekday">
                {day}
              </div>
            ))}
            {calendarDays.map((dayData) => {
              const { day, dateKey, month: dayMonth } = dayData;
              const isToday = dateKey === todayKey;
              const isSelected = dateKey === selectedDate;
              const isCurrentMonth = dayMonth === displayMonth;

              return (
                <div
                  key={dateKey}
                  className={`date-picker-day ${isToday ? 'today' : ''} ${isSelected ? 'selected' : ''} ${!isCurrentMonth ? 'other-month' : ''}`}
                  onClick={() => handleDateSelect(dateKey)}
                >
                  {day}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

export default DatePicker;


