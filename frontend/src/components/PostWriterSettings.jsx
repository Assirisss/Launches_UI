import React, { useState, useEffect } from 'react';
import './PostWriter.css';
import { getSetting, saveSetting, deleteSetting } from '../api/settings';
import { getSystemPrompt } from '../api/admin';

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

const DEFAULT_REGENERATE_PROMPT = `Ты эксперт по написанию постов для Telegram. 
Твоя задача - переписать пост с учетом пожеланий пользователя, сохраняя суть и улучшая его.

Важные требования:
- Используй Telegram форматирование: *жирный*, _курсив_, \`код\`, [ссылка](url)
- Сохраняй структуру и основную идею поста
- Учитывай все пожелания пользователя
- Пост должен быть интересным и цепляющим
- Длина поста должна быть оптимальной для Telegram`;

const DEFAULT_REGENERATE_TEMPLATE = `Перепиши следующий пост с учетом пожеланий пользователя:

ТЕКУЩИЙ ПОСТ:
{post}

ПОЖЕЛАНИЯ ПОЛЬЗОВАТЕЛЯ:
{feedback}

Перепиши пост, учитывая все пожелания, но сохраняя основную суть и структуру. Используй Telegram форматирование.`;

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
  const [regeneratePrompt, setRegeneratePrompt] = useState(DEFAULT_REGENERATE_PROMPT);
  const [regenerateTemplate, setRegenerateTemplate] = useState(DEFAULT_REGENERATE_TEMPLATE);
  const [showLogs, setShowLogs] = useState(true);
  const [useBooksLibrary, setUseBooksLibrary] = useState(true);
  const [useKnowledgeGraph, setUseKnowledgeGraph] = useState(true);
  const [models, setModels] = useState(DEFAULT_MODELS);
  const [newModel, setNewModel] = useState({ label: '', cost: '', apiModel: '' });
  const [errors, setErrors] = useState({});
  const [showAddModel, setShowAddModel] = useState(false);
  const [expandedSections, setExpandedSections] = useState({
    systemPrompt: false,
    promptTemplate: false,
    regeneratePrompt: false,
    regenerateTemplate: false,
    models: false,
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
      const userSettings = await getSetting('post_writer');

      if (userSettings && userSettings.systemPrompt) {
        // Если у пользователя есть свои настройки - используем их
        if (userSettings.systemPrompt) setSystemPrompt(userSettings.systemPrompt);
        if (userSettings.promptTemplate) setPromptTemplate(userSettings.promptTemplate);
        if (userSettings.regeneratePrompt) setRegeneratePrompt(userSettings.regeneratePrompt);
        if (userSettings.regenerateTemplate) setRegenerateTemplate(userSettings.regenerateTemplate);
        if (userSettings.showLogs !== undefined) setShowLogs(userSettings.showLogs);
        if (userSettings.useBooksLibrary !== undefined) setUseBooksLibrary(userSettings.useBooksLibrary);
        if (userSettings.useKnowledgeGraph !== undefined) setUseKnowledgeGraph(userSettings.useKnowledgeGraph);
        if (userSettings.availableModels) {
          // Объединяем дефолтные модели с сохраненными
          const defaultModelsMap = new Map(DEFAULT_MODELS.map(m => [m.value, m]));
          const savedModels = userSettings.availableModels.map(m => ({
            ...m,
            isDefault: defaultModelsMap.has(m.value)
          }));
          setModels(savedModels);
        }
        return;
      }

      // 2. Если нет user settings, пытаемся загрузить system prompts (из админки)
      try {
        const systemPrompts = await getSystemPrompt('post_writer');
        if (systemPrompts && systemPrompts.systemPrompt) {
          if (systemPrompts.systemPrompt) setSystemPrompt(systemPrompts.systemPrompt);
          if (systemPrompts.promptTemplate) setPromptTemplate(systemPrompts.promptTemplate);
          if (systemPrompts.regeneratePrompt) setRegeneratePrompt(systemPrompts.regeneratePrompt);
          if (systemPrompts.regenerateTemplate) setRegenerateTemplate(systemPrompts.regenerateTemplate);
          if (systemPrompts.showLogs !== undefined) setShowLogs(systemPrompts.showLogs);
          if (systemPrompts.useBooksLibrary !== undefined) setUseBooksLibrary(systemPrompts.useBooksLibrary);
          if (systemPrompts.useKnowledgeGraph !== undefined) setUseKnowledgeGraph(systemPrompts.useKnowledgeGraph);
          if (systemPrompts.availableModels) {
            const defaultModelsMap = new Map(DEFAULT_MODELS.map(m => [m.value, m]));
            const savedModels = systemPrompts.availableModels.map(m => ({
              ...m,
              isDefault: defaultModelsMap.has(m.value)
            }));
            setModels(savedModels);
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
      setPromptTemplate(DEFAULT_PROMPT_TEMPLATE);
      setRegeneratePrompt(DEFAULT_REGENERATE_PROMPT);
      setRegenerateTemplate(DEFAULT_REGENERATE_TEMPLATE);
      setShowLogs(true);
      setUseBooksLibrary(true);
      setUseKnowledgeGraph(true);
      setModels(DEFAULT_MODELS);

    } catch (e) {
      console.error('Error loading post writer settings:', e);
      // В случае ошибки используем defaults
      setSystemPrompt(DEFAULT_SYSTEM_PROMPT);
      setPromptTemplate(DEFAULT_PROMPT_TEMPLATE);
      setRegeneratePrompt(DEFAULT_REGENERATE_PROMPT);
      setRegenerateTemplate(DEFAULT_REGENERATE_TEMPLATE);
      setShowLogs(true);
      setUseBooksLibrary(true);
      setUseKnowledgeGraph(true);
      setModels(DEFAULT_MODELS);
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

  const handleSave = async () => {
    if (!validate()) {
      return;
    }

    const settings = {
      systemPrompt,
      promptTemplate,
      regeneratePrompt,
      regenerateTemplate,
      showLogs,
      useBooksLibrary,
      useKnowledgeGraph,
      availableModels: models,
    };

    try {
      await saveSetting('post_writer', settings);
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
      await deleteSetting('post_writer');
      console.log('User post_writer settings deleted, reloading defaults');

      // Перезагружаем настройки (будут загружены system prompts или defaults)
      await loadSettings();
    } catch (e) {
      console.error('Error deleting post_writer settings:', e);
      // Даже если удаление не удалось, просто устанавливаем defaults локально
      setSystemPrompt(DEFAULT_SYSTEM_PROMPT);
      setPromptTemplate(DEFAULT_PROMPT_TEMPLATE);
      setRegeneratePrompt(DEFAULT_REGENERATE_PROMPT);
      setRegenerateTemplate(DEFAULT_REGENERATE_TEMPLATE);
      setShowLogs(true);
      setUseBooksLibrary(true);
      setUseKnowledgeGraph(true);
      setModels(DEFAULT_MODELS);
    }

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

  // Блокировка прокрутки фона при открытом модальном окне
  useEffect(() => {
    if (isOpen) {
      // Сохраняем текущую позицию прокрутки
      const scrollY = window.scrollY;
      // Блокируем прокрутку body
      document.body.style.position = 'fixed';
      document.body.style.top = `-${scrollY}px`;
      document.body.style.width = '100%';
      document.body.style.overflow = 'hidden';
      
      return () => {
        // Восстанавливаем прокрутку при закрытии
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
          <h2>⚙️ Настройки генерации постов</h2>
          <button className="settings-close-btn" onClick={onClose}>✕</button>
        </div>

        <div className="settings-modal-content">
          {/* System Prompt */}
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
                  Этот промпт задает роль и стиль для модели при генерации поста
                </small>
              </div>
            )}
          </div>

          {/* Prompt Template */}
          <div className="settings-section">
            <button
              type="button"
              className="settings-section-toggle"
              onClick={() => toggleSection('promptTemplate')}
            >
              <span className="toggle-icon">{expandedSections.promptTemplate ? '🔽' : '▶️'}</span>
              <span className="toggle-text">Шаблон промпта</span>
            </button>
            {expandedSections.promptTemplate && (
              <div className="settings-section-content">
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
            )}
          </div>

          {/* Regenerate Prompt */}
          <div className="settings-section">
            <button
              type="button"
              className="settings-section-toggle"
              onClick={() => toggleSection('regeneratePrompt')}
            >
              <span className="toggle-icon">{expandedSections.regeneratePrompt ? '🔽' : '▶️'}</span>
              <span className="toggle-text">Системный промпт для перегенерации</span>
            </button>
            {expandedSections.regeneratePrompt && (
              <div className="settings-section-content">
                <label htmlFor="regenerate-prompt">
                  Системный промпт для перегенерации:
                </label>
                <textarea
                  id="regenerate-prompt"
                  className="settings-textarea"
                  value={regeneratePrompt}
                  onChange={(e) => {
                    setRegeneratePrompt(e.target.value);
                    if (errors.regeneratePrompt) {
                      setErrors({ ...errors, regeneratePrompt: '' });
                    }
                  }}
                  rows={15}
                  placeholder="Введите системный промпт для перегенерации поста"
                />
                {errors.regeneratePrompt && (
                  <div className="settings-error">{errors.regeneratePrompt}</div>
                )}
                <small className="settings-hint">
                  Этот промпт используется при перегенерации поста с учетом пожеланий пользователя
                </small>
              </div>
            )}
          </div>

          {/* Regenerate Template */}
          <div className="settings-section">
            <button
              type="button"
              className="settings-section-toggle"
              onClick={() => toggleSection('regenerateTemplate')}
            >
              <span className="toggle-icon">{expandedSections.regenerateTemplate ? '🔽' : '▶️'}</span>
              <span className="toggle-text">Шаблон промпта для перегенерации</span>
            </button>
            {expandedSections.regenerateTemplate && (
              <div className="settings-section-content">
                <label htmlFor="regenerate-template">
                  Шаблон промпта для перегенерации:
                </label>
                <textarea
                  id="regenerate-template"
                  className="settings-textarea"
                  value={regenerateTemplate}
                  onChange={(e) => {
                    setRegenerateTemplate(e.target.value);
                    if (errors.regenerateTemplate) {
                      setErrors({ ...errors, regenerateTemplate: '' });
                    }
                  }}
                  rows={10}
                  placeholder="Шаблон с плейсхолдерами: {post}, {feedback}"
                />
                {errors.regenerateTemplate && (
                  <div className="settings-error">{errors.regenerateTemplate}</div>
                )}
                <small className="settings-hint">
                  Используйте плейсхолдеры: {'{post}'} - текущий пост, {'{feedback}'} - пожелания пользователя. Этот шаблон определяет, как передать пост и пожелания модели.
                </small>
              </div>
            )}
          </div>

          {/* Show Logs Toggle */}
          <div className="settings-section">
            <label htmlFor="show-logs" className="checkbox-label" style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer' }}>
              <input
                id="show-logs"
                type="checkbox"
                checked={showLogs}
                onChange={(e) => setShowLogs(e.target.checked)}
              />
              <span>Показывать логи процесса генерации</span>
            </label>
          </div>

          {/* Use Books Library Toggle */}
          <div className="settings-section">
            <label htmlFor="use-books-library" className="checkbox-label" style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer' }}>
              <input
                id="use-books-library"
                type="checkbox"
                checked={useBooksLibrary}
                onChange={(e) => setUseBooksLibrary(e.target.checked)}
              />
              <span>📚 Использовать библиотеку книг по написанию постов</span>
            </label>
          </div>

          {/* Use Knowledge Graph Toggle */}
          <div className="settings-section">
            <label htmlFor="use-knowledge-graph" className="checkbox-label" style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer' }}>
              <input
                id="use-knowledge-graph"
                type="checkbox"
                checked={useKnowledgeGraph}
                onChange={(e) => setUseKnowledgeGraph(e.target.checked)}
              />
              <span>🕸️ Использовать граф знаний</span>
            </label>
          </div>

          {/* Models Management */}
          <div className="settings-section">
            <button
              type="button"
              className="settings-section-toggle"
              onClick={() => toggleSection('models')}
            >
              <span className="toggle-icon">{expandedSections.models ? '🔽' : '▶️'}</span>
              <span className="toggle-text">Управление моделями</span>
            </button>
            {expandedSections.models && (
              <div className="settings-section-content">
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

