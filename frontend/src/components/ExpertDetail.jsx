import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import './ExpertDetail.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Editable Field Component
function EditableField({ 
  label, 
  value, 
  fieldName, 
  onSave, 
  type = 'text',
  placeholder = '',
  options = null,
  className = '',
  dataAttribute = null
}) {
  const [isEditing, setIsEditing] = useState(false);
  const [editValue, setEditValue] = useState(value || '');
  const [isSaving, setIsSaving] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    // Update editValue when value prop changes (after save)
    setEditValue(value || '');
  }, [value]);

  useEffect(() => {
    if (isEditing && inputRef.current) {
      if (type === 'textarea') {
        inputRef.current.focus();
        inputRef.current.select();
      } else if (type === 'select') {
        // For select, immediately focus to prepare for dropdown
        // The dropdown will open on the next click or automatically in some browsers
        requestAnimationFrame(() => {
          if (inputRef.current) {
            inputRef.current.focus();
          }
        });
      } else {
        inputRef.current.focus();
      }
    }
  }, [isEditing, type]);

  const handleClick = (e) => {
    if (!isEditing) {
      setIsEditing(true);
      // For select type, prevent default to avoid double-click issue
      if (type === 'select') {
        e.preventDefault();
        e.stopPropagation();
      }
    }
  };

  const handleSave = async (newValue = null) => {
    const valueToSave = newValue !== null ? newValue : editValue;
    if (valueToSave !== (value || '')) {
      setIsSaving(true);
      try {
        await onSave(fieldName, valueToSave || null);
      } catch (err) {
        console.error('Error saving field:', err);
        setEditValue(value || '');
      } finally {
        setIsSaving(false);
      }
    }
    setIsEditing(false);
  };

  const handleCancel = () => {
    setEditValue(value || '');
    setIsEditing(false);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && type !== 'textarea') {
      e.preventDefault();
      handleSave();
    } else if (e.key === 'Escape') {
      handleCancel();
    }
  };

  const handleBlur = (e) => {
    // Don't save if clicking on action buttons
    if (e.relatedTarget && (
      e.relatedTarget.classList.contains('expert-detail-save-btn') ||
      e.relatedTarget.classList.contains('expert-detail-cancel-btn')
    )) {
      return;
    }
    // Delay to allow click on save button
    setTimeout(() => {
      if (!isSaving && isEditing) {
        handleSave();
      }
    }, 200);
  };

  const displayValue = value || placeholder || 'Нажмите для редактирования';

  if (isEditing) {
    if (type === 'textarea') {
      return (
        <div className={`expert-detail-info-item ${className}`}>
          <label>{label}</label>
          <div className="expert-detail-editing-wrapper">
            <textarea
              ref={inputRef}
              className="expert-detail-info-value expert-detail-editable"
              value={editValue}
              onChange={(e) => setEditValue(e.target.value)}
              onKeyDown={handleKeyDown}
              onBlur={handleBlur}
              placeholder={placeholder}
              rows={4}
            />
            <div className="expert-detail-edit-actions">
              <button 
                className="expert-detail-save-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  handleSave();
                }}
                disabled={isSaving}
              >
                {isSaving ? '...' : '✓'}
              </button>
              <button 
                className="expert-detail-cancel-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  handleCancel();
                }}
                disabled={isSaving}
              >
                ✕
              </button>
            </div>
          </div>
        </div>
      );
    } else if (type === 'select') {
      const handleSelectChange = async (e) => {
        const newValue = e.target.value;
        const valueToSave = newValue === '' ? null : newValue;
        const currentValue = value || '';
        
        // Save immediately with new value
        if (newValue !== currentValue) {
          setIsSaving(true);
          try {
            console.log('Saving priority:', fieldName, 'old:', currentValue, 'new:', valueToSave);
            await onSave(fieldName, valueToSave);
            // Don't update editValue here - it will be updated via useEffect when value prop changes
          } catch (err) {
            console.error('Error saving field:', err);
            // Revert to original value on error
            setEditValue(value || '');
            alert(err.message || 'Ошибка сохранения приоритета');
          } finally {
            setIsSaving(false);
            // Close editing after a short delay to allow state update
            setTimeout(() => {
              setIsEditing(false);
            }, 100);
          }
        } else {
          // No change, just close editing
          setIsEditing(false);
        }
      };

      // Get priority class and data attribute for select to maintain styling
      const getPriorityDataAttr = () => {
        if (!editValue) return null;
        if (editValue === 'Низкий') return { 'data-priority': 'low' };
        if (editValue === 'Средний') return { 'data-priority': 'medium' };
        if (editValue === 'Высокий') return { 'data-priority': 'high' };
        return null;
      };
      
      const priorityDataAttr = getPriorityDataAttr();
      const priorityClass = priorityDataAttr 
        ? `expert-detail-priority expert-detail-editable`
        : 'expert-detail-info-value expert-detail-editable';
      
      return (
        <div className={`expert-detail-info-item ${className}`}>
          <label>{label}</label>
          <div className="expert-detail-editing-wrapper">
            <select
              ref={inputRef}
              className={priorityClass}
              value={editValue}
              onChange={handleSelectChange}
              disabled={isSaving}
              {...priorityDataAttr}
            >
              <option value="">Не выбран</option>
              {options.map(opt => (
                <option key={opt} value={opt}>{opt}</option>
              ))}
            </select>
            {isSaving && (
              <span style={{ marginLeft: '8px', color: '#666' }}>Сохранение...</span>
            )}
          </div>
        </div>
      );
    } else {
      return (
        <div className={`expert-detail-info-item ${className}`}>
          <label>{label}</label>
          <div className="expert-detail-editing-wrapper">
            <input
              ref={inputRef}
              type={type}
              className="expert-detail-info-value expert-detail-editable"
              value={editValue}
              onChange={(e) => setEditValue(e.target.value)}
              onKeyDown={handleKeyDown}
              onBlur={handleBlur}
              placeholder={placeholder}
            />
            <div className="expert-detail-edit-actions">
              <button 
                className="expert-detail-save-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  handleSave();
                }}
                disabled={isSaving}
              >
                {isSaving ? '...' : '✓'}
              </button>
              <button 
                className="expert-detail-cancel-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  handleCancel();
                }}
                disabled={isSaving}
              >
                ✕
              </button>
            </div>
          </div>
        </div>
      );
    }
  }

  // Display mode
  const displayClassName = type === 'select' && value 
    ? `expert-detail-info-value expert-detail-clickable expert-detail-priority ${!value ? 'expert-detail-empty' : ''}`
    : `expert-detail-info-value expert-detail-clickable ${!value ? 'expert-detail-empty' : ''}`;

  // For telegram and youtube, show as link if it's a URL
  const renderDisplayValue = () => {
    if (!value) {
      return <span className="expert-detail-placeholder-text">{placeholder || 'Нажмите для редактирования'}</span>;
    }
    
    if (fieldName === 'telegram' && value) {
      const telegramUrl = value.startsWith('http') ? value : `https://t.me/${value.replace('@', '')}`;
      return (
        <a 
          href={telegramUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="expert-detail-link"
          onClick={(e) => e.stopPropagation()}
        >
          {value}
        </a>
      );
    }
    
    if (fieldName === 'youtube' && value) {
      return (
        <a 
          href={value}
          target="_blank"
          rel="noopener noreferrer"
          className="expert-detail-link"
          onClick={(e) => e.stopPropagation()}
        >
          {value}
        </a>
      );
    }
    
    return value;
  };

  // Special handling for select to open immediately
  const handleSelectClick = (e) => {
    if (!isEditing) {
      e.preventDefault();
      setIsEditing(true);
      // Immediately focus the select after state update
      setTimeout(() => {
        if (inputRef.current) {
          inputRef.current.focus();
          // Try to open dropdown by dispatching mousedown
          const mouseEvent = new MouseEvent('mousedown', {
            bubbles: true,
            cancelable: true,
            view: window
          });
          inputRef.current.dispatchEvent(mouseEvent);
        }
      }, 0);
    }
  };

  return (
    <div className={`expert-detail-info-item ${className}`}>
      <label>{label}</label>
      <div 
        className={displayClassName}
        onClick={type === 'select' ? handleSelectClick : handleClick}
        {...(dataAttribute ? { [dataAttribute.name]: dataAttribute.value } : {})}
      >
        {renderDisplayValue()}
      </div>
    </div>
  );
}

function ExpertDetail() {
  const { expertId } = useParams();
  const navigate = useNavigate();
  const [expert, setExpert] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadExpert();
  }, [expertId]);

  const loadExpert = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts/${expertId}`);
      setExpert(response.data);
    } catch (err) {
      console.error('Error loading expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки эксперта';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleBack = () => {
    navigate('/expert-selection');
  };

  const handleFieldSave = async (fieldName, value) => {
    try {
      const updateData = { [fieldName]: value };
      console.log('Saving field:', fieldName, 'with value:', value);
      const response = await axios.put(`${API_BASE_URL}/api/v1/experts/${expertId}`, updateData);
      console.log('Save response:', response.data);
      setExpert(response.data);
    } catch (err) {
      console.error('Error updating expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка обновления эксперта';
      throw new Error(errorMsg);
    }
  };

  if (loading) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-loading">
          Загрузка информации об эксперте...
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-header">
          <button className="expert-detail-back-button" onClick={handleBack}>
            ← Назад к списку
          </button>
        </div>
        <div className="expert-detail-error">
          {error}
        </div>
      </div>
    );
  }

  if (!expert) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-header">
          <button className="expert-detail-back-button" onClick={handleBack}>
            ← Назад к списку
          </button>
        </div>
        <div className="expert-detail-error">
          Эксперт не найден
        </div>
      </div>
    );
  }

  return (
    <div className="expert-detail-container">
      <div className="expert-detail-header">
        <button className="expert-detail-back-button" onClick={handleBack}>
          ← Назад к списку
        </button>
        <h2 className="expert-detail-title">{expert.name}</h2>
      </div>

      <div className="expert-detail-content">
        <div className="expert-detail-section">
          <h3 className="expert-detail-section-title">Основная информация</h3>
          <div className="expert-detail-info-grid">
            <EditableField
              label="Имя"
              value={expert.name}
              fieldName="name"
              onSave={handleFieldSave}
              type="text"
              placeholder="Введите имя эксперта"
            />
            <EditableField
              label="Ниша"
              value={expert.niche}
              fieldName="niche"
              onSave={handleFieldSave}
              type="text"
              placeholder="Введите нишу эксперта"
            />
            <EditableField
              label="Приоритет"
              value={expert.priority}
              fieldName="priority"
              onSave={handleFieldSave}
              type="select"
              options={['Низкий', 'Средний', 'Высокий']}
              className="expert-detail-priority-wrapper"
              dataAttribute={expert.priority ? {
                name: 'data-priority',
                value: expert.priority === 'Низкий' ? 'low' : expert.priority === 'Средний' ? 'medium' : 'high'
              } : null}
            />
            <EditableField
              label="Описание"
              value={expert.description}
              fieldName="description"
              onSave={handleFieldSave}
              type="textarea"
              placeholder="Введите описание эксперта"
              className="expert-detail-description"
            />
          </div>
        </div>

        {/* Контакты и ссылки */}
        <div className="expert-detail-section">
          <h3 className="expert-detail-section-title">Контакты и ссылки</h3>
          <div className="expert-detail-info-grid">
            <EditableField
              label="Telegram"
              value={expert.telegram}
              fieldName="telegram"
              onSave={handleFieldSave}
              type="text"
              placeholder="@username или ссылка"
            />
            <EditableField
              label="YouTube"
              value={expert.youtube}
              fieldName="youtube"
              onSave={handleFieldSave}
              type="url"
              placeholder="https://youtube.com/..."
            />
          </div>
        </div>
      </div>
    </div>
  );
}

export default ExpertDetail;
