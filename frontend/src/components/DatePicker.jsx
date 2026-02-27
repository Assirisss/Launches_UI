import React, { useState, useMemo } from 'react';
import './ContentPlan2.css';

function DatePicker({ value, onChange, onBlur }) {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedDate, setSelectedDate] = useState(value || '');
  const [currentMonth, setCurrentMonth] = useState(new Date().getMonth());
  const [currentYear, setCurrentYear] = useState(new Date().getFullYear());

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
      const dateKey = `${currentDate.getFullYear()}-${String(currentDate.getMonth() + 1).padStart(2, '0')}-${String(currentDate.getDate()).padStart(2, '0')}`;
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
  }, [currentMonth, currentYear]);

  const weekDays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
  const monthNames = [
    'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
    'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'
  ];

  const today = new Date();
  const displayMonth = currentMonth;
  const displayYear = currentYear;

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

  const goToToday = () => {
    const today = new Date();
    setCurrentMonth(today.getMonth());
    setCurrentYear(today.getFullYear());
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

  const todayKey = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;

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
            <button className="date-picker-nav-btn" onClick={goToPreviousMonth}>←</button>
            <h4>{monthNames[displayMonth]} {displayYear}</h4>
            <button className="date-picker-nav-btn" onClick={goToNextMonth}>→</button>
          </div>
          <div className="date-picker-today-btn-container">
            <button className="date-picker-today-btn" onClick={goToToday}>Сегодня</button>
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

