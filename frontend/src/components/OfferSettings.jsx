import React, { useState, useEffect } from 'react';
import './ExpertDetail.css';
import { getSetting, saveSetting, deleteSetting } from '../api/settings';
import { getSystemPrompt } from '../api/admin';

const DEFAULT_OFFER_PROMPT = `Ты - копирайтер для Telegram. Твоя задача - написать оффер (предложение о сотрудничестве) эксперту от продюсера/агента.
Оффер должен быть:
- Убедительным и цепляющим
- Показывать ценность и выгоды сотрудничества для эксперта
- Подчеркивать, что продюсер/агент может помочь эксперту в развитии
- Использовать Telegram форматирование: *жирный* для ключевых слов, эмодзи (2-3 на оффер)
- Длиной до 1024 символов
- Состоять из 2-3 абзацев: заголовок с предложением, описание выгод, призыв к действию

Пиши на русском языке. Помни: ты пишешь оффер ЭКСПЕРТУ с предложением работы/сотрудничества.`;

const DEFAULT_USER_PROMPT = `Напиши оффер следующему эксперту с предложением сотрудничества на тему: "{topic}"

{expert_info}

{analysis_section}

{posts_context}

Напиши оффер от продюсера/агента эксперту, который покажет выгоды сотрудничества и заинтересует эксперта. Используй информацию из анализа эксперта, чтобы сделать оффер более персонализированным и релевантным. Оффер должен быть обращен к эксперту (используй "ты", "вас" и т.д.).`;

function OfferSettings({ isOpen, onClose, onSave }) {
  const [offerPrompt, setOfferPrompt] = useState(DEFAULT_OFFER_PROMPT);
  const [userPrompt, setUserPrompt] = useState(DEFAULT_USER_PROMPT);
  const [errors, setErrors] = useState({});

  // Загрузка настроек из API
  useEffect(() => {
    if (isOpen) {
      loadSettings();
    }
  }, [isOpen]);

  const loadSettings = async () => {
    try {
      // 1. Сначала пытаемся загрузить user settings (персональные настройки пользователя)
      const userSettings = await getSetting('offer');

      if (userSettings && userSettings.systemPrompt) {
        // Если у пользователя есть свои настройки - используем их
        setOfferPrompt(userSettings.systemPrompt || DEFAULT_OFFER_PROMPT);
        setUserPrompt(userSettings.userPrompt || DEFAULT_USER_PROMPT);
        return;
      }

      // 2. Если нет user settings, пытаемся загрузить system prompts (из админки)
      try {
        const systemPrompts = await getSystemPrompt('offer');
        if (systemPrompts && systemPrompts.systemPrompt) {
          setOfferPrompt(systemPrompts.systemPrompt || DEFAULT_OFFER_PROMPT);
          setUserPrompt(systemPrompts.userPrompt || DEFAULT_USER_PROMPT);
          return;
        }
      } catch (e) {
        // Если админских настроек нет (404) или нет доступа (403) - это нормально
        // Просто используем hardcoded defaults
        console.log('System prompts not found, using defaults');
      }

      // 3. Если нет ни user settings, ни system prompts - используем hardcoded defaults
      setOfferPrompt(DEFAULT_OFFER_PROMPT);
      setUserPrompt(DEFAULT_USER_PROMPT);

    } catch (e) {
      console.error('Error loading offer settings:', e);
      // В случае ошибки используем defaults
      setOfferPrompt(DEFAULT_OFFER_PROMPT);
      setUserPrompt(DEFAULT_USER_PROMPT);
    }
  };

  const validate = () => {
    const newErrors = {};

    if (!offerPrompt || !offerPrompt.trim()) {
      newErrors.offerPrompt = 'Промпт не может быть пустым';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSave = async () => {
    if (!validate()) {
      return;
    }

    const settings = {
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
      // Удаляем user settings из API
      await deleteSetting('offer');
      console.log('User offer settings deleted, reloading defaults');

      // Перезагружаем настройки (будут загружены system prompts или defaults)
      await loadSettings();
    } catch (e) {
      console.error('Error deleting offer settings:', e);
      // Даже если удаление не удалось, просто устанавливаем defaults локально
      setOfferPrompt(DEFAULT_OFFER_PROMPT);
      setUserPrompt(DEFAULT_USER_PROMPT);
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
