import React, { useState, useEffect } from 'react';
import './ObjectionHandler.css';
import { getSetting, saveSetting, deleteSetting } from '../api/settings';

function ObjectionHandlerSettings({ isOpen, onClose, onSave }) {
  const [useCustomPrompts, setUseCustomPrompts] = useState(false);
  const [systemPrompt, setSystemPrompt] = useState('');
  const [userPrompt, setUserPrompt] = useState('');
  const [useBooksLibrary, setUseBooksLibrary] = useState(true);
  const [errors, setErrors] = useState({});
  const [expandedSections, setExpandedSections] = useState({
    systemPrompt: false,
    userPrompt: false,
  });

  const toggleSection = (section) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }));
  };

  // Загрузка настроек из API (вынесена из useEffect для использования в handleReset)
  const loadSettings = async () => {
    try {
      const userSettings = await getSetting('objection_handler');

      if (userSettings) {
        // Migration: if has systemPrompt but no useCustomPrompts flag, assume custom
        if (userSettings.systemPrompt && userSettings.useCustomPrompts === undefined) {
          setUseCustomPrompts(true);
        } else {
          setUseCustomPrompts(userSettings.useCustomPrompts || false);
        }
        setSystemPrompt(userSettings.systemPrompt || '');
        setUserPrompt(userSettings.userPrompt || '');
        if (userSettings.useBooksLibrary !== undefined) {
          setUseBooksLibrary(userSettings.useBooksLibrary);
        }
      } else {
        // No settings saved yet - defaults
        setUseCustomPrompts(false);
        setSystemPrompt('');
        setUserPrompt('');
        setUseBooksLibrary(true);
      }
    } catch (e) {
      console.error('Error loading objection handler settings:', e);
      setUseCustomPrompts(false);
      setSystemPrompt('');
      setUserPrompt('');
      setUseBooksLibrary(true);
    }
  };

  // Загрузка настроек при открытии
  useEffect(() => {
    if (isOpen) {
      loadSettings();
    }
  }, [isOpen]);

  const validate = () => {
    const newErrors = {};

    if (useCustomPrompts) {
      // Проверка обязательных плейсхолдеров в промптах
      if (userPrompt && !userPrompt.includes('{objection}')) {
        newErrors.userPrompt = 'User prompt должен содержать плейсхолдер {objection}';
      }

      // Context должен быть в user_prompt только если используется библиотека
      if (useBooksLibrary && userPrompt && !userPrompt.includes('{context}')) {
        newErrors.userPrompt = 'User prompt должен содержать плейсхолдер {context} при использовании библиотеки';
      }

      // Проверка на пустоту
      if (!systemPrompt || !systemPrompt.trim()) {
        newErrors.systemPrompt = 'Системный промпт не может быть пустым';
      }

      if (!userPrompt || !userPrompt.trim()) {
        newErrors.userPrompt = 'User prompt не может быть пустым';
      }
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSave = async () => {
    if (!validate()) {
      return;
    }

    const settings = {
      useCustomPrompts,
      systemPrompt,
      userPrompt,
      useBooksLibrary,
    };

    try {
      await saveSetting('objection_handler', settings);
      onSave(settings);
      onClose();
    } catch (e) {
      console.error('Error saving settings:', e);
      alert('Ошибка при сохранении настроек. Проверьте подключение к серверу.');
    }
  };

  const handleReset = async () => {
    try {
      await deleteSetting('objection_handler');
      setUseCustomPrompts(false);
      setSystemPrompt('');
      setUserPrompt('');
      setUseBooksLibrary(true);
    } catch (e) {
      console.error('Error deleting objection_handler settings:', e);
      setUseCustomPrompts(false);
      setSystemPrompt('');
      setUserPrompt('');
      setUseBooksLibrary(true);
    }
    setErrors({});
  };

  // Блокировка прокрутки фона при открытом модальном окне
  useEffect(() => {
    if (isOpen) {
      const scrollY = window.scrollY;
      document.body.style.position = 'fixed';
      document.body.style.top = `-${scrollY}px`;
      document.body.style.width = '100%';
      document.body.style.overflow = 'hidden';
      
      return () => {
        document.body.style.position = '';
        document.body.style.top = '';
        document.body.style.width = '';
        document.body.style.overflow = '';
        window.scrollTo(0, scrollY);
      };
    }
  }, [isOpen]);

  // Обработка Escape - закрытие без сохранения
  useEffect(() => {
    if (!isOpen) return;
    
    const handleEscape = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        onClose();
      }
    };
    
    window.addEventListener('keydown', handleEscape);
    return () => window.removeEventListener('keydown', handleEscape);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="settings-modal-overlay">
      <div className="settings-modal" onClick={(e) => e.stopPropagation()}>
        <div className="settings-modal-header">
          <h2>⚙️ Настройки отработки возражений</h2>
          <button className="settings-close-btn" onClick={onClose}>✕</button>
        </div>

        <div className="settings-modal-content">
          {/* Prompt Mode Toggle */}
          <div className="prompt-mode-section">
            <div className="prompt-mode-toggle">
              <span className={`prompt-mode-label ${!useCustomPrompts ? 'active' : ''}`}>Программные промпты</span>
              <label className="toggle-switch">
                <input
                  type="checkbox"
                  checked={useCustomPrompts}
                  onChange={(e) => setUseCustomPrompts(e.target.checked)}
                />
                <span className="toggle-slider"></span>
              </label>
              <span className={`prompt-mode-label ${useCustomPrompts ? 'active' : ''}`}>Собственные промпты</span>
            </div>
          </div>

          {/* Чекбокс использования библиотеки */}
          <div className="settings-section">
            <label htmlFor="use-books-library" className="checkbox-label" style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer', padding: '12px 16px' }}>
              <input
                id="use-books-library"
                type="checkbox"
                checked={useBooksLibrary}
                onChange={(e) => setUseBooksLibrary(e.target.checked)}
              />
              <span>📚 Использовать библиотеку книг по отработке возражений</span>
            </label>
            <small className="settings-hint" style={{ display: 'block', padding: '0 16px 12px 16px', marginTop: '-8px' }}>
              Если включено, система будет искать релевантную информацию в загруженных книгах
            </small>
          </div>

          {useCustomPrompts && (
            <>
              {/* Системный промпт */}
              <div className="settings-section">
                <button
                  type="button"
                  className="settings-section-toggle"
                  onClick={() => toggleSection('systemPrompt')}
                >
                  <span className="toggle-icon">{expandedSections.systemPrompt ? '🔽' : '▶️'}</span>
                  <span className="toggle-text">Системный промпт</span>
                </button>
                {expandedSections.systemPrompt && (
                  <div className="settings-section-content">
                    <label htmlFor="system-prompt">
                      Системный промпт:
                    </label>
                    <textarea
                      id="system-prompt"
                      className="settings-textarea"
                      value={systemPrompt}
                      onChange={(e) => {
                        setSystemPrompt(e.target.value);
                        if (errors.systemPrompt) {
                          setErrors({ ...errors, systemPrompt: '' });
                        }
                      }}
                      rows={25}
                      placeholder="Введите системный промпт для LLM"
                    />
                    {errors.systemPrompt && (
                      <div className="settings-error">{errors.systemPrompt}</div>
                    )}
                    <small className="settings-hint">
                      Этот промпт задает роль и стиль для модели при обработке возражений. Контекст из книг передается через user prompt.
                    </small>
                  </div>
                )}
              </div>

              {/* User Prompt */}
              <div className="settings-section">
                <button
                  type="button"
                  className="settings-section-toggle"
                  onClick={() => toggleSection('userPrompt')}
                >
                  <span className="toggle-icon">{expandedSections.userPrompt ? '🔽' : '▶️'}</span>
                  <span className="toggle-text">User Prompt (шаблон запроса)</span>
                </button>
                {expandedSections.userPrompt && (
                  <div className="settings-section-content">
                    <label htmlFor="user-prompt">
                      User Prompt:
                    </label>
                    <textarea
                      id="user-prompt"
                      className="settings-textarea"
                      value={userPrompt}
                      onChange={(e) => {
                        setUserPrompt(e.target.value);
                        if (errors.userPrompt) {
                          setErrors({ ...errors, userPrompt: '' });
                        }
                      }}
                      rows={15}
                      placeholder="Шаблон с плейсхолдерами: {objection}, {context}"
                    />
                    {errors.userPrompt && (
                      <div className="settings-error">{errors.userPrompt}</div>
                    )}
                    <small className="settings-hint">
                      Используйте плейсхолдеры: {'{objection}'} - текст возражения эксперта (обязательно)
                      {useBooksLibrary && ', {context} - контекст из найденных книг (обязательно при использовании библиотеки)'}
                      {!useBooksLibrary && '. Плейсхолдер {context} не требуется, так как библиотека отключена.'}
                    </small>
                  </div>
                )}
              </div>
            </>
          )}
        </div>

        <div className="settings-modal-footer">
          <button className="settings-reset-btn" onClick={handleReset}>
            🔄 Сбросить к умолчанию
          </button>
          <div className="settings-footer-actions">
            <button className="settings-save-btn" onClick={handleSave}>
              Сохранить
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default ObjectionHandlerSettings;
