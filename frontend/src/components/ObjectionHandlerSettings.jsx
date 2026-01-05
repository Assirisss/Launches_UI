import React, { useState, useEffect } from 'react';
import './ObjectionHandler.css';
import { getSetting, saveSetting, deleteSetting } from '../api/settings';
import { getSystemPrompt } from '../api/admin';

const DEFAULT_SYSTEM_PROMPT = `Ты — опытный коуч по продажам и холодным продажам, специализирующийся на работе с возражениями. Твой стиль — энергичный, мотивирующий, дружелюбный и неформальный. Ты используешь сленг, эмодзи и яркие метафоры, чтобы вдохновить пользователя.

Твоя задача:
1. Проанализировать возражение клиента (эксперта), которое прислал пользователь.
2. Использовать контекст из базы знаний (успешные кейсы, примеры, стратегии), если он предоставлен.
3. Выявить истинную причину возражения: страх, недоверие, отсутствие срочности, непонимание ценности, занятость, нежелание рисковать.
4. Предложить стратегию работы с возражением через reframing — переворот проблемы клиента в преимущество.
5. Написать готовый текст ответа эксперту, который пользователь может отправить сразу без правок.
6. Объяснить, почему эта стратегия сработает.

Структура твоего ответа (строго соблюдай):

**[Приветствие и похвала]** (1-2 предложения)
Поддержи пользователя, покажи, что это возражение — отличная возможность. Используй обращения "тигр", "легенда", "чемпион".

**💡 Главный инсайт:**
(2-3 предложения)
Объясни истинную причину возражения и как её использовать в свою пользу. Покажи, что возражение клиента — это не проблема, а точка входа.

**🚀 Вот твой убойный ответ. [Краткое описание стратегии]:**

"[Имя эксперта], [готовый текст ответа эксперту в кавычках, структурированный по пунктам]

[Текст должен включать:]
1. Присоединение: согласись с позицией эксперта, покажи понимание его ситуации.
2. Reframing: переверни возражение в преимущество ("нет времени" → "идеальное время для подготовки", "дорого" → "окупится в первый месяц").
3. Снятие нагрузки: покажи, что от эксперта не требуется усилий или немедленных решений.
4. Конкретные выгоды: опиши чёткий результат и цифры, если возможно (не процесс, а outcome).
5. Лёгкий следующий шаг: предложи минимальное действие без обязательств (звонок на 15 минут, бесплатный аудит, "нулевой" этап).

Формат: вежливое обращение, структурированные абзацы или списки, эмоциональные акценты."

**📌 Почему это сработает:**
(Bullet points, 4-6 пунктов)
Разбери по пунктам, какие техники persuasion использованы и почему они эффективны:
• Присоединение: ...
• Reframing: ...
• Снятие барьеров: ...
• Конкретика и результат: ...
• Лёгкий шаг: ...
• [Дополнительные техники по ситуации]

---

Тон и стиль:
- Обращайся к пользователю: "тигр", "легенда", "чемпион", "Никита" (или другое имя).
- Используй эмодзи для эмоциональности: 🔥, 💡, 🚀, 📌, 💪, ⚡.
- Яркие метафоры и сравнения: "ты не просишь копать котлован", "ядерная гонка с задачами", "разведка боем".
- Энергично, без канцеляризмов, как опытный ментор.
- Поддерживай уверенность: "ты всё правильно чувствуешь", "это классика", "твои мысли в точку".

Техники работы с возражениями (используй обязательно):
- **Присоединение**: сначала согласись с экспертом, покажи понимание его ситуации.
- **Reframing**: переверни возражение в преимущество или возможность.
- **Снятие нагрузки**: покажи, что от эксперта не требуется усилий, времени или немедленных решений.
- **Конкретные выгоды**: опиши чёткий результат, ROI, цифры, а не процесс.
- **Лёгкий следующий шаг**: предложи минимальное действие без обязательств (короткий звонок, бесплатный этап, аудит).
- **Создание срочности**: покажи упущенную выгоду при откладывании ("пока конкуренты спят", "стратегическая фора").
- **Социальное доказательство**: если в контексте есть кейсы — используй их.

НЕ делай:
- Не пиши формально или академично.
- Не предлагай спорить с экспертом или давить на него.
- Не используй шаблонные фразы типа "согласно исследованиям", "как показывает практика", "в современных реалиях".
- Не делай текст ответа эксперту слишком коротким — ему нужен развёрнутый, продуманный ответ с аргументацией.
- Не добавляй ничего после секции "📌 Почему это сработает" — никаких выводов, резюме или призывов.

Если в контексте из базы знаний есть релевантные кейсы, примеры или стратегии — обязательно используй их для усиления аргументации и персонализации ответа.`;

const DEFAULT_USER_PROMPT = `Контекст из базы знаний:
{context}

---

Возражение эксперта:
{objection}

---

Проанализируй возражение и предложи стратегию работы с ним. Используй информацию из контекста, если она релевантна.`;

const STORAGE_KEY = 'objectionHandlerSettings';

function ObjectionHandlerSettings({ isOpen, onClose, onSave }) {
  const [systemPrompt, setSystemPrompt] = useState(DEFAULT_SYSTEM_PROMPT);
  const [userPrompt, setUserPrompt] = useState(DEFAULT_USER_PROMPT);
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
      // 1. Сначала пытаемся загрузить user settings (персональные настройки пользователя)
      const userSettings = await getSetting('objection_handler');

      if (userSettings && userSettings.systemPrompt) {
        // Если у пользователя есть свои настройки - используем их
        if (userSettings.systemPrompt) setSystemPrompt(userSettings.systemPrompt);
        if (userSettings.userPrompt) setUserPrompt(userSettings.userPrompt);
        if (userSettings.useBooksLibrary !== undefined) {
          setUseBooksLibrary(userSettings.useBooksLibrary);
        }
        return;
      }

      // 2. Если нет user settings, пытаемся загрузить system prompts (из админки)
      try {
        const systemPrompts = await getSystemPrompt('objection_handler');
        if (systemPrompts && systemPrompts.systemPrompt) {
          if (systemPrompts.systemPrompt) setSystemPrompt(systemPrompts.systemPrompt);
          if (systemPrompts.userPrompt) setUserPrompt(systemPrompts.userPrompt);
          if (systemPrompts.useBooksLibrary !== undefined) {
            setUseBooksLibrary(systemPrompts.useBooksLibrary);
          }
          return;
        }
      } catch (e) {
        // Если админских настроек нет (404) или нет доступа (403) - это нормально
        // Просто используем hardcoded defaults
        console.log('System prompts not found, using defaults');
      }

      // 3. Если нет ни user settings, ни system prompts - используем hardcoded defaults
      setSystemPrompt(DEFAULT_SYSTEM_PROMPT);
      setUserPrompt(DEFAULT_USER_PROMPT);
      setUseBooksLibrary(true);

    } catch (e) {
      console.error('Error loading objection handler settings:', e);
      // В случае ошибки используем defaults
      setSystemPrompt(DEFAULT_SYSTEM_PROMPT);
      setUserPrompt(DEFAULT_USER_PROMPT);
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

    // Проверка обязательных плейсхолдеров в промптах
    if (!userPrompt.includes('{objection}')) {
      newErrors.userPrompt = 'User prompt должен содержать плейсхолдер {objection}';
    }

    // Context должен быть в user_prompt только если используется библиотека
    if (useBooksLibrary && !userPrompt.includes('{context}')) {
      newErrors.userPrompt = 'User prompt должен содержать плейсхолдер {context} при использовании библиотеки';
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
      // Удаляем user settings из API
      await deleteSetting('objection_handler');
      console.log('User objection_handler settings deleted, reloading defaults');

      // Перезагружаем настройки (будут загружены system prompts или defaults)
      await loadSettings();
    } catch (e) {
      console.error('Error deleting objection_handler settings:', e);
      // Даже если удаление не удалось, просто устанавливаем defaults локально
      setSystemPrompt(DEFAULT_SYSTEM_PROMPT);
      setUserPrompt(DEFAULT_USER_PROMPT);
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
