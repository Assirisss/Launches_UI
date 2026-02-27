import React, { useState, useEffect } from 'react';
import './ExpertDetail.css';
import { getSetting, saveSetting, deleteSetting } from '../api/settings';

function OfferSettings({ isOpen, onClose, onSave }) {
  const [useCustomPrompts, setUseCustomPrompts] = useState(false);
  const [offerPrompt, setOfferPrompt] = useState('');
  const [userPrompt, setUserPrompt] = useState('');
  const [errors, setErrors] = useState({});

  // Загрузка настроек из API
  useEffect(() => {
    if (isOpen) {
      loadSettings();
    }
  }, [isOpen]);

  const loadSettings = async () => {
    try {
      const userSettings = await getSetting('offer');

      if (userSettings) {
        // Migration: if has systemPrompt but no useCustomPrompts flag, assume custom
        if (userSettings.systemPrompt && userSettings.useCustomPrompts === undefined) {
          setUseCustomPrompts(true);
        } else {
          setUseCustomPrompts(userSettings.useCustomPrompts || false);
        }
        setOfferPrompt(userSettings.systemPrompt || '');
        setUserPrompt(userSettings.userPrompt || '');
      } else {
        // No settings saved yet - defaults
        setUseCustomPrompts(false);
        setOfferPrompt('');
        setUserPrompt('');
      }
    } catch (e) {
      console.error('Error loading offer settings:', e);
      setUseCustomPrompts(false);
      setOfferPrompt('');
      setUserPrompt('');
    }
  };

  const validate = () => {
    const newErrors = {};

    if (useCustomPrompts) {
      if (!offerPrompt || !offerPrompt.trim()) {
        newErrors.offerPrompt = 'Промпт не может быть пустым';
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
      systemPrompt: offerPrompt,
      userPrompt: userPrompt,
    };

    try {
      // Сохраняем в user settings через API
      await saveSetting('offer', settings);
      onSave(settings);
      onClose();
    } catch (e) {
      console.error('Error saving offer settings:', e);
      alert('Ошибка при сохранении настроек. Проверьте подключение к серверу.');
    }
  };

  const handleReset = async () => {
    try {
      await deleteSetting('offer');
      setUseCustomPrompts(false);
      setOfferPrompt('');
      setUserPrompt('');
    } catch (e) {
      console.error('Error deleting offer settings:', e);
      setUseCustomPrompts(false);
      setOfferPrompt('');
      setUserPrompt('');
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
    <div className="settings-modal-overlay" onClick={onClose}>
      <div className="settings-modal" onClick={(e) => e.stopPropagation()}>
        <div className="settings-modal-header">
          <h2>⚙️ Настройки генерации оффера</h2>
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

          {useCustomPrompts && (
            <>
              <div className="settings-section">
                <div className="settings-section-content">
                  <label htmlFor="offer-prompt">
                    Системный промпт для генерации оффера:
                  </label>
                  <textarea
                    id="offer-prompt"
                    className="settings-textarea"
                    value={offerPrompt}
                    onChange={(e) => {
                      setOfferPrompt(e.target.value);
                      if (errors.offerPrompt) {
                        setErrors({ ...errors, offerPrompt: '' });
                      }
                    }}
                    rows={20}
                    placeholder="Введите системный промпт для генерации оффера"
                  />
                  {errors.offerPrompt && (
                    <div className="settings-error">{errors.offerPrompt}</div>
                  )}
                  <small className="settings-hint">
                    Этот промпт задает роль и стиль для модели при генерации оффера.
                  </small>
                </div>
              </div>

              <div className="settings-section">
                <div className="settings-section-content">
                  <label htmlFor="user-prompt">
                    Пользовательский промпт (шаблон):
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
                    rows={20}
                    placeholder="Введите шаблон пользовательского промпта для генерации оффера"
                  />
                  {errors.userPrompt && (
                    <div className="settings-error">{errors.userPrompt}</div>
                  )}
                  <small className="settings-hint">
                    Этот промпт определяет структуру запроса к модели. Используйте переменные: {`{topic}`} - тема оффера, {`{expert_info}`} - информация об эксперте, {`{analysis_section}`} - секция с анализом эксперта (если есть), {`{posts_context}`} - контекст из постов эксперта (если есть).
                  </small>
                </div>
              </div>
            </>
          )}
        </div>

        <div className="settings-modal-footer">
          <button className="settings-reset-btn" onClick={handleReset}>
            🔄 Сбросить к умолчанию
          </button>
          <div className="settings-footer-actions">
            <button className="settings-cancel-btn" onClick={onClose}>
              Отмена
            </button>
            <button className="settings-save-btn" onClick={handleSave}>
              Сохранить
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default OfferSettings;
