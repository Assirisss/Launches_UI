import React, { useState, useEffect } from 'react';
import './ObjectionHandler.css';
import { getSetting, saveSetting } from '../api/settings';

const DEFAULT_SYSTEM_PROMPT = `Ты - опытный эксперт по работе с возражениями продюсера, который помогает отрабатывать возражения экспертов.

Используй следующую информацию из библиотеки книг по возражениям для формулирования ответа:

{context}

Твоя задача:
1. Проанализировать возражение эксперта
2. Используя информацию из приведенных источников, сформулировать эффективный ответ
3. Ответ должен быть убедительным, профессиональным и учитывать психологию человека
4. Используй техники из источников, но адаптируй их под конкретную ситуацию
5. Будь конкретным и практичным

Формат ответа:
- Начни сразу с текста, который можно отправить эксперту
- Пиши от первого лица
- Используй дружелюбный, но профессиональный тон
- Длина ответа: 3-7 предложений`;

const DEFAULT_USER_PROMPT = `Возражение эксперта:
"{objection}"

Помоги мне сформулировать ответ на это возражение, используя информацию из предоставленных источников.`;

const STORAGE_KEY = 'objectionHandlerSettings';

function ObjectionHandlerSettings({ isOpen, onClose, onSave }) {
  const [systemPrompt, setSystemPrompt] = useState(DEFAULT_SYSTEM_PROMPT);
  const [userPrompt, setUserPrompt] = useState(DEFAULT_USER_PROMPT);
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

  // Загрузка настроек из API
  useEffect(() => {
    if (isOpen) {
      const loadSettings = async () => {
        try {
          const settings = await getSetting('objection_handler');
          if (settings) {
            if (settings.systemPrompt) setSystemPrompt(settings.systemPrompt);
            if (settings.userPrompt) setUserPrompt(settings.userPrompt);
          }
        } catch (e) {
          console.error('Error loading settings:', e);
        }
      };
      loadSettings();
    }
  }, [isOpen]);

  const validate = () => {
    const newErrors = {};

    // Проверка обязательных плейсхолдеров в промптах
    if (!userPrompt.includes('{objection}')) {
      newErrors.userPrompt = 'User prompt должен содержать плейсхолдер {objection}';
    }

    if (!systemPrompt.includes('{context}')) {
      newErrors.systemPrompt = 'System prompt должен содержать плейсхолдер {context}';
    }

    // Проверка на пустоту
    if (!systemPrompt || !systemPrompt.trim()) {
      newErrors.systemPrompt = 'Системный промпт не может быть пустым';
    }

    if (!userPrompt || !userPrompt.trim()) {
      newErrors.userPrompt = 'User prompt не может быть пустым';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSave = async () => {
    if (!validate()) {
      return;
    }

    const settings = {
      systemPrompt,
      userPrompt,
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

  const handleReset = () => {
    setSystemPrompt(DEFAULT_SYSTEM_PROMPT);
    setUserPrompt(DEFAULT_USER_PROMPT);
    setErrors({});
  };

  if (!isOpen) return null;

  return (
    <div className="settings-modal-overlay" onClick={onClose}>
      <div className="settings-modal" onClick={(e) => e.stopPropagation()}>
        <div className="settings-header">
          <h2>⚙️ Настройки отработки возражений</h2>
          <button className="close-btn" onClick={onClose}>✕</button>
        </div>

        <div className="settings-content">
          {/* Системный промпт */}
          <div className="settings-section">
            <div className="section-header" onClick={() => toggleSection('systemPrompt')}>
              <h3>
                {expandedSections.systemPrompt ? '▼' : '▶'} Системный промпт
              </h3>
              <span className="section-hint">
                Контекст для AI модели. Должен содержать {'{context}'}
              </span>
            </div>
            {expandedSections.systemPrompt && (
              <div className="section-content">
                <textarea
                  value={systemPrompt}
                  onChange={(e) => setSystemPrompt(e.target.value)}
                  rows={12}
                  placeholder="Введите системный промпт..."
                  className={errors.systemPrompt ? 'error' : ''}
                />
                {errors.systemPrompt && (
                  <div className="error-message">{errors.systemPrompt}</div>
                )}
                <div className="prompt-help">
                  <strong>Доступные плейсхолдеры:</strong>
                  <ul>
                    <li><code>{'{context}'}</code> - контекст из найденных книг (обязательно)</li>
                  </ul>
                </div>
              </div>
            )}
          </div>

          {/* User Prompt */}
          <div className="settings-section">
            <div className="section-header" onClick={() => toggleSection('userPrompt')}>
              <h3>
                {expandedSections.userPrompt ? '▼' : '▶'} User Prompt (шаблон запроса)
              </h3>
              <span className="section-hint">
                Шаблон запроса к AI. Должен содержать {'{objection}'}
              </span>
            </div>
            {expandedSections.userPrompt && (
              <div className="section-content">
                <textarea
                  value={userPrompt}
                  onChange={(e) => setUserPrompt(e.target.value)}
                  rows={8}
                  placeholder="Введите шаблон user prompt..."
                  className={errors.userPrompt ? 'error' : ''}
                />
                {errors.userPrompt && (
                  <div className="error-message">{errors.userPrompt}</div>
                )}
                <div className="prompt-help">
                  <strong>Доступные плейсхолдеры:</strong>
                  <ul>
                    <li><code>{'{objection}'}</code> - текст возражения эксперта (обязательно)</li>
                  </ul>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="settings-footer">
          <button className="reset-btn" onClick={handleReset}>
            🔄 Сбросить по умолчанию
          </button>
          <div className="footer-actions">
            <button className="cancel-btn" onClick={onClose}>
              Отмена
            </button>
            <button className="save-btn" onClick={handleSave}>
              💾 Сохранить
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export default ObjectionHandlerSettings;
