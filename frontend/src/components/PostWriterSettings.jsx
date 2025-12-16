import React, { useState, useEffect } from 'react';
import './PostWriter.css';

const DEFAULT_SYSTEM_PROMPT = `Ты копирайтер для Telegram. Пиши посты до 1024 символов.

ФОРМАТ:
- *жирный* для ключевых слов (2-3 на пост)
- Эмодзи: 🎯 💡 ✨ ⚡ (2-3 на пост)
- 3 абзаца: заголовок, основная мысль, вывод

ПРИМЕР:
🎯 *Заголовок поста*

Первый абзац с **ключевым словом** и контекстом.

💡 Вывод с призывом к действию.`;

const DEFAULT_PROMPT_TEMPLATE = `Тема: {topic}{meaning_part}

Информация:
{context}

Напиши пост для Telegram (до 1024 символов) с эмодзи и *жирным* выделением.`;

const DEFAULT_MODELS = [
  { value: 'gpt-4o', label: 'OpenAI: GPT-4o', cost: '≈ $0.003', visible: true, apiModel: 'openai/gpt-4o', isDefault: true },
  { value: 'gpt-4o-mini', label: 'OpenAI: GPT-4o Mini', cost: '≈ $0.001', visible: true, apiModel: 'openai/gpt-4o-mini', isDefault: true },
  { value: 'gpt-4.1', label: 'OpenAI: GPT-4.1', cost: '≈ $0.002', visible: true, apiModel: 'openai/gpt-4.1', isDefault: true },
  { value: 'claude-sonnet-4', label: 'Claude Sonnet 4', cost: '≈ $0.003', visible: true, apiModel: 'anthropic/claude-sonnet-4', isDefault: true },
  { value: 'claude-opus-4', label: 'Claude Opus 4', cost: '≈ $0.015', visible: true, apiModel: 'anthropic/claude-opus-4', isDefault: true },
  { value: 'deepseek-v3', label: 'DeepSeek V3', cost: '≈ $0.001', visible: true, apiModel: 'deepseek/deepseek-chat-v3.1', isDefault: true },
];

const STORAGE_KEY = 'postWriterSettings';

// Функция для конвертации стоимости из долларов в рубли
const convertToRubles = (costStr) => {
  // Извлекаем число из строки вида "≈ $0.003"
  const match = costStr.match(/\$?([\d.]+)/);
  if (!match) return '';
  
  const dollars = parseFloat(match[1]);
  if (isNaN(dollars)) return '';
  
  // Курс доллара к рублю (примерно 95 руб за доллар на декабрь 2024)
  const exchangeRate = 95;
  const rubles = dollars * exchangeRate;
  
  // Форматируем результат
  if (rubles < 0.01) {
    // Если меньше 1 копейки, показываем в копейках с большей точностью
    return `≈ ${(rubles * 100).toFixed(2)} коп.`;
  } else if (rubles < 1) {
    // Если меньше 1 рубля, показываем в копейках
    return `≈ ${Math.round(rubles * 100)} коп.`;
  } else {
    // Если больше 1 рубля, показываем в рублях
    return `≈ ${rubles.toFixed(2)}₽`;
  }
};

function PostWriterSettings({ isOpen, onClose, onSave }) {
  const [systemPrompt, setSystemPrompt] = useState(DEFAULT_SYSTEM_PROMPT);
  const [promptTemplate, setPromptTemplate] = useState(DEFAULT_PROMPT_TEMPLATE);
  const [models, setModels] = useState(DEFAULT_MODELS);
  const [newModel, setNewModel] = useState({ label: '', cost: '', apiModel: '' });
  const [errors, setErrors] = useState({});
  const [showAddModel, setShowAddModel] = useState(false);

  // Загрузка настроек из localStorage
  useEffect(() => {
    if (isOpen) {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        try {
          const settings = JSON.parse(saved);
          if (settings.systemPrompt) setSystemPrompt(settings.systemPrompt);
          if (settings.promptTemplate) setPromptTemplate(settings.promptTemplate);
          if (settings.availableModels) {
            // Объединяем дефолтные модели с сохраненными
            const defaultModelsMap = new Map(DEFAULT_MODELS.map(m => [m.value, m]));
            const savedModels = settings.availableModels.map(m => ({
              ...m,
              isDefault: defaultModelsMap.has(m.value)
            }));
            setModels(savedModels);
          }
        } catch (e) {
          console.error('Error loading settings:', e);
        }
      }
    }
  }, [isOpen]);

  const validate = () => {
    const newErrors = {};
    
    // Проверка обязательных плейсхолдеров в шаблоне
    if (!promptTemplate.includes('{topic}')) {
      newErrors.promptTemplate = 'Шаблон должен содержать плейсхолдер {topic}';
    }
    if (!promptTemplate.includes('{context}')) {
      if (newErrors.promptTemplate) {
        newErrors.promptTemplate += ' и {context}';
      } else {
        newErrors.promptTemplate = 'Шаблон должен содержать плейсхолдер {context}';
      }
    }
    
    // Проверка системного промпта
    if (!systemPrompt || !systemPrompt.trim()) {
      newErrors.systemPrompt = 'Системный промпт не может быть пустым';
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSave = () => {
    if (!validate()) {
      return;
    }

    const settings = {
      systemPrompt,
      promptTemplate,
      availableModels: models,
    };

    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    onSave(settings);
    onClose();
  };

  const handleReset = () => {
    setSystemPrompt(DEFAULT_SYSTEM_PROMPT);
    setPromptTemplate(DEFAULT_PROMPT_TEMPLATE);
    setModels(DEFAULT_MODELS);
    setErrors({});
  };

  const toggleModelVisibility = (value) => {
    setModels(models.map(m => 
      m.value === value ? { ...m, visible: !m.visible } : m
    ));
  };

  const addCustomModel = () => {
    const newErrors = { ...errors };
    
    if (!newModel.label.trim()) {
      newErrors.newModel = 'Название модели обязательно';
      setErrors(newErrors);
      return;
    }
    
    if (!newModel.apiModel.trim()) {
      newErrors.newModel = 'API Model Name обязательно';
      setErrors(newErrors);
      return;
    }

    const value = newModel.label.toLowerCase().replace(/\s+/g, '-');
    if (models.some(m => m.value === value)) {
      newErrors.newModel = 'Модель с таким названием уже существует';
      setErrors(newErrors);
      return;
    }

    setModels([...models, {
      value,
      label: newModel.label.trim(),
      cost: newModel.cost.trim() || '≈ $0.001',
      visible: true,
      apiModel: newModel.apiModel.trim(),
      isDefault: false,
    }]);

    setNewModel({ label: '', cost: '', apiModel: '' });
    setErrors({ ...errors, newModel: '' });
  };

  const removeCustomModel = (value) => {
    setModels(models.filter(m => m.value !== value));
  };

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
          <h2>⚙️ Настройки генерации постов</h2>
          <button className="settings-close-btn" onClick={onClose}>✕</button>
        </div>

        <div className="settings-modal-content">
          {/* System Prompt */}
          <div className="settings-section">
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
              Этот промпт задает роль и стиль для модели при генерации поста
            </small>
          </div>

          {/* Prompt Template */}
          <div className="settings-section">
            <label htmlFor="prompt-template">
              Шаблон промпта:
            </label>
            <textarea
              id="prompt-template"
              className="settings-textarea"
              value={promptTemplate}
              onChange={(e) => {
                setPromptTemplate(e.target.value);
                if (errors.promptTemplate) {
                  setErrors({ ...errors, promptTemplate: '' });
                }
              }}
              rows={8}
              placeholder="Шаблон с плейсхолдерами: {topic}, {meaning}, {context}"
            />
            {errors.promptTemplate && (
              <div className="settings-error">{errors.promptTemplate}</div>
            )}
            <small className="settings-hint">
              Используйте плейсхолдеры: {'{topic}'} - тема поста, {'{meaning}'} - смысл (если указан), {'{context}'} - информация из LightRAG
            </small>
          </div>

          {/* Models Management */}
          <div className="settings-section">
            <label>Управление моделями:</label>
            
            {/* Список моделей */}
            <div className="models-list">
              {models.map(model => (
                <div key={model.value} className="model-item">
                  <div className="model-item-main">
                    <input
                      type="checkbox"
                      id={`model-${model.value}`}
                      checked={model.visible}
                      onChange={() => toggleModelVisibility(model.value)}
                      disabled={!model.visible && models.filter(m => m.visible).length === 1}
                    />
                    <label htmlFor={`model-${model.value}`} className="model-label">
                      <strong>{model.label}</strong>
                      <span className="model-details">
                        {model.cost} ({convertToRubles(model.cost)}) • {model.apiModel}
                      </span>
                    </label>
                  </div>
                  {!model.isDefault && (
                    <button
                      className="model-remove-btn"
                      onClick={() => removeCustomModel(model.value)}
                      title="Удалить модель"
                    >
                      🗑️
                    </button>
                  )}
                </div>
              ))}
            </div>

            {/* Добавление новой модели */}
            <div className="add-model-toggle-section">
              <button
                type="button"
                className="toggle-add-model-btn"
                onClick={() => setShowAddModel(!showAddModel)}
              >
                <span className="toggle-icon">{showAddModel ? '🔽' : '▶️'}</span>
                <span className="toggle-text">
                  {showAddModel ? 'Скрыть' : 'Показать'} добавление кастомных моделей
                </span>
              </button>
            </div>
            
            {showAddModel && (
              <div className="add-model-section">
                <h4>Добавить кастомную модель:</h4>
                <div className="add-model-form">
                  <input
                    type="text"
                    placeholder="Название (например: GPT-4 Turbo)"
                    value={newModel.label}
                    onChange={(e) => setNewModel({ ...newModel, label: e.target.value })}
                    className="add-model-input"
                  />
                  <input
                    type="text"
                    placeholder="API Model Name (например: gpt-4-turbo)"
                    value={newModel.apiModel}
                    onChange={(e) => setNewModel({ ...newModel, apiModel: e.target.value })}
                    className="add-model-input"
                  />
                  <input
                    type="text"
                    placeholder="Стоимость (например: ≈ $0.0015)"
                    value={newModel.cost}
                    onChange={(e) => setNewModel({ ...newModel, cost: e.target.value })}
                    className="add-model-input"
                  />
                  <button
                    className="add-model-btn"
                    onClick={addCustomModel}
                  >
                    ➕ Добавить
                  </button>
                </div>
                {errors.newModel && (
                  <div className="settings-error">{errors.newModel}</div>
                )}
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

export default PostWriterSettings;

