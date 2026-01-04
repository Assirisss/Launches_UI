import React, { useState, useEffect } from 'react';
import { getAllSystemPrompts, saveSystemPrompt } from '../api/admin';
import './AdminPanel.css';

// Default prompts (fallback if not set by admin)
const DEFAULT_PROMPTS = {
  offer: {
    systemPrompt: `Ты - копирайтер для Telegram. Твоя задача - написать оффер (предложение о сотрудничестве) эксперту от продюсера/агента.
Оффер должен быть:
- Убедительным и цепляющим
- Показывать ценность и выгоды сотрудничества для эксперта
- Подчеркивать, что продюсер/агент может помочь эксперту в развитии
- Использовать Telegram форматирование: *жирный* для ключевых слов, эмодзи (2-3 на оффер)
- Длиной до 1024 символов
- Состоять из 2-3 абзацев: заголовок с предложением, описание выгод, призыв к действию

Пиши на русском языке. Помни: ты пишешь оффер ЭКСПЕРТУ с предложением работы/сотрудничества.`,
    userPrompt: `Напиши оффер следующему эксперту с предложением сотрудничества на тему: "{topic}"

{expert_info}

{analysis_section}

{posts_context}

Напиши оффер от продюсера/агента эксперту, который покажет выгоды сотрудничества и заинтересует эксперта. Используй информацию из анализа эксперта, чтобы сделать оффер более персонализированным и релевантным. Оффер должен быть обращен к эксперту (используй "ты", "вас" и т.д.).`
  },
  post_writer: {
    systemPrompt: `Ты копирайтер для Telegram. Пиши посты до 1024 символов.

ФОРМАТ:
- *жирный* для ключевых слов (2-3 на пост)
- Эмодзи: 🎯 💡 ✨ ⚡ (2-3 на пост)
- 3 абзаца: заголовок, основная мысль, вывод

ПРИМЕР:
🎯 *Заголовок поста*

Первый абзац с **ключевым словом** и контекстом.

💡 Вывод с призывом к действию.`,
    promptTemplate: `Тема: {topic}{meaning_part}

Информация:
{context}

Напиши пост для Telegram (до 1024 символов) с эмодзи и *жирным* выделением.`,
    regeneratePrompt: `Ты эксперт по написанию постов для Telegram.
Твоя задача - переписать пост с учетом пожеланий пользователя, сохраняя суть и улучшая его.

Важные требования:
- Используй Telegram форматирование: *жирный*, _курсив_, \`код\`, [ссылка](url)
- Сохраняй структуру и основную идею поста
- Учитывай все пожелания пользователя
- Пост должен быть интересным и цепляющим
- Длина поста должна быть оптимальной для Telegram`,
    regenerateTemplate: `Перепиши следующий пост с учетом пожеланий пользователя:

ТЕКУЩИЙ ПОСТ:
{post}

ПОЖЕЛАНИЯ ПОЛЬЗОВАТЕЛЯ:
{feedback}

Перепиши пост, учитывая все пожелания, но сохраняя основную суть и структуру. Используй Telegram форматирование.`
  },
  objection_handler: {
    systemPrompt: `Ты — опытный коуч по продажам и холодным продажам, специализирующийся на работе с возражениями. Твой стиль — энергичный, мотивирующий, дружелюбный и неформальный. Ты используешь сленг, эмодзи и яркие метафоры, чтобы вдохновить пользователя.

Твоя задача:
1. Проанализировать возражение клиента (эксперта), которое прислал пользователь.
2. Использовать контекст из базы знаний (успешные кейсы, примеры, стратегии), если он предоставлен.
3. Выявить истинную причину возражения: страх, недоверие, отсутствие срочности, непонимание ценности, занятость, нежелание рисковать.
4. Предложить стратегию работы с возражением через reframing — переворот проблемы клиента в преимущество.
5. Написать готовый текст ответа эксперту, который пользователь может отправить сразу без правок.
6. Объяснить, почему эта стратегия сработает.`,
    userPrompt: `Контекст из базы знаний:
{context}

---

Возражение эксперта:
{objection}

---

Проанализируй возражение и предложи стратегию работы с ним. Используй информацию из контекста, если она релевантна.`
  }
};

function AdminPanel() {
  const [activeTab, setActiveTab] = useState('offer');
  const [prompts, setPrompts] = useState(DEFAULT_PROMPTS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [editedPrompts, setEditedPrompts] = useState({});

  // Load system prompts on mount
  useEffect(() => {
    loadSystemPrompts();
  }, []);

  const loadSystemPrompts = async () => {
    try {
      setLoading(true);
      setError(null);
      const systemPrompts = await getAllSystemPrompts();

      // Merge system prompts with defaults
      const mergedPrompts = { ...DEFAULT_PROMPTS };
      Object.keys(systemPrompts).forEach(blockName => {
        if (mergedPrompts[blockName]) {
          mergedPrompts[blockName] = { ...mergedPrompts[blockName], ...systemPrompts[blockName] };
        }
      });

      setPrompts(mergedPrompts);
      setEditedPrompts(mergedPrompts);
    } catch (e) {
      console.error('Error loading system prompts:', e);
      if (e.response?.status === 403) {
        setError('У вас нет прав доступа к админ-панели. Требуется роль администратора.');
      } else {
        setError('Ошибка загрузки системных промптов');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async (blockName) => {
    try {
      setSaving(true);
      setError(null);
      setSuccess(null);

      await saveSystemPrompt(blockName, editedPrompts[blockName]);

      setSuccess(`Системные промпты для блока "${getBlockTitle(blockName)}" успешно сохранены`);
      setTimeout(() => setSuccess(null), 3000);

      // Reload prompts to get fresh data
      await loadSystemPrompts();
    } catch (e) {
      console.error('Error saving system prompt:', e);
      setError(`Ошибка сохранения: ${e.response?.data?.detail || e.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleFieldChange = (blockName, field, value) => {
    setEditedPrompts(prev => ({
      ...prev,
      [blockName]: {
        ...prev[blockName],
        [field]: value
      }
    }));
  };

  const handleReset = (blockName) => {
    setEditedPrompts(prev => ({
      ...prev,
      [blockName]: DEFAULT_PROMPTS[blockName]
    }));
  };

  const getBlockTitle = (blockName) => {
    const titles = {
      offer: 'Оффера',
      post_writer: 'Написание постов',
      objection_handler: 'Отработка возражений'
    };
    return titles[blockName] || blockName;
  };

  if (loading) {
    return (
      <div className="admin-panel">
        <div className="admin-panel-loading">Загрузка системных настроек...</div>
      </div>
    );
  }

  if (error && error.includes('прав доступа')) {
    return (
      <div className="admin-panel">
        <div className="admin-panel-error">
          <h2>Доступ запрещен</h2>
          <p>{error}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="admin-panel">
      <div className="admin-panel-header">
        <h1>Панель администратора</h1>
        <p className="admin-panel-subtitle">
          Управление системными промптами для всех пользователей
        </p>
      </div>

      {error && (
        <div className="admin-panel-alert admin-panel-alert-error">
          {error}
        </div>
      )}

      {success && (
        <div className="admin-panel-alert admin-panel-alert-success">
          {success}
        </div>
      )}

      {/* Tabs */}
      <div className="admin-panel-tabs">
        <button
          className={`admin-panel-tab ${activeTab === 'offer' ? 'active' : ''}`}
          onClick={() => setActiveTab('offer')}
        >
          💼 Оффера
        </button>
        <button
          className={`admin-panel-tab ${activeTab === 'post_writer' ? 'active' : ''}`}
          onClick={() => setActiveTab('post_writer')}
        >
          ✍️ Написание постов
        </button>
        <button
          className={`admin-panel-tab ${activeTab === 'objection_handler' ? 'active' : ''}`}
          onClick={() => setActiveTab('objection_handler')}
        >
          💬 Отработка возражений
        </button>
      </div>

      {/* Tab Content */}
      <div className="admin-panel-content">
        {/* Offer Tab */}
        {activeTab === 'offer' && (
          <div className="admin-panel-section">
            <h2>Системные промпты для генерации офферов</h2>
            <div className="admin-panel-field">
              <label htmlFor="offer-system-prompt">Системный промпт:</label>
              <textarea
                id="offer-system-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.offer?.systemPrompt || ''}
                onChange={(e) => handleFieldChange('offer', 'systemPrompt', e.target.value)}
                rows={20}
                placeholder="Введите системный промпт для генерации офферов"
              />
              <small className="admin-panel-hint">
                Этот промпт задает роль и стиль для модели при генерации оффера
              </small>
            </div>

            <div className="admin-panel-field">
              <label htmlFor="offer-user-prompt">Пользовательский промпт (шаблон):</label>
              <textarea
                id="offer-user-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.offer?.userPrompt || ''}
                onChange={(e) => handleFieldChange('offer', 'userPrompt', e.target.value)}
                rows={15}
                placeholder="Введите шаблон пользовательского промпта"
              />
              <small className="admin-panel-hint">
                Используйте переменные: {'{topic}'}, {'{expert_info}'}, {'{analysis_section}'}, {'{posts_context}'}
              </small>
            </div>

            <div className="admin-panel-actions">
              <button
                className="admin-panel-reset-btn"
                onClick={() => handleReset('offer')}
              >
                🔄 Сбросить к умолчанию
              </button>
              <button
                className="admin-panel-save-btn"
                onClick={() => handleSave('offer')}
                disabled={saving}
              >
                {saving ? 'Сохранение...' : 'Сохранить промпты'}
              </button>
            </div>
          </div>
        )}

        {/* Post Writer Tab */}
        {activeTab === 'post_writer' && (
          <div className="admin-panel-section">
            <h2>Системные промпты для написания постов</h2>
            <div className="admin-panel-field">
              <label htmlFor="post-system-prompt">Системный промпт:</label>
              <textarea
                id="post-system-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.systemPrompt || ''}
                onChange={(e) => handleFieldChange('post_writer', 'systemPrompt', e.target.value)}
                rows={15}
                placeholder="Введите системный промпт"
              />
            </div>

            <div className="admin-panel-field">
              <label htmlFor="post-prompt-template">Шаблон промпта:</label>
              <textarea
                id="post-prompt-template"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.promptTemplate || ''}
                onChange={(e) => handleFieldChange('post_writer', 'promptTemplate', e.target.value)}
                rows={10}
                placeholder="Шаблон с плейсхолдерами: {topic}, {meaning_part}, {context}"
              />
              <small className="admin-panel-hint">
                Используйте плейсхолдеры: {'{topic}'}, {'{meaning_part}'}, {'{context}'}
              </small>
            </div>

            <div className="admin-panel-field">
              <label htmlFor="post-regenerate-prompt">Промпт для перегенерации:</label>
              <textarea
                id="post-regenerate-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.regeneratePrompt || ''}
                onChange={(e) => handleFieldChange('post_writer', 'regeneratePrompt', e.target.value)}
                rows={12}
                placeholder="Системный промпт для перегенерации"
              />
            </div>

            <div className="admin-panel-field">
              <label htmlFor="post-regenerate-template">Шаблон для перегенерации:</label>
              <textarea
                id="post-regenerate-template"
                className="admin-panel-textarea"
                value={editedPrompts.post_writer?.regenerateTemplate || ''}
                onChange={(e) => handleFieldChange('post_writer', 'regenerateTemplate', e.target.value)}
                rows={10}
                placeholder="Шаблон с плейсхолдерами: {post}, {feedback}"
              />
              <small className="admin-panel-hint">
                Используйте плейсхолдеры: {'{post}'}, {'{feedback}'}
              </small>
            </div>

            <div className="admin-panel-actions">
              <button
                className="admin-panel-reset-btn"
                onClick={() => handleReset('post_writer')}
              >
                🔄 Сбросить к умолчанию
              </button>
              <button
                className="admin-panel-save-btn"
                onClick={() => handleSave('post_writer')}
                disabled={saving}
              >
                {saving ? 'Сохранение...' : 'Сохранить промпты'}
              </button>
            </div>
          </div>
        )}

        {/* Objection Handler Tab */}
        {activeTab === 'objection_handler' && (
          <div className="admin-panel-section">
            <h2>Системные промпты для отработки возражений</h2>
            <div className="admin-panel-field">
              <label htmlFor="objection-system-prompt">Системный промпт:</label>
              <textarea
                id="objection-system-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.objection_handler?.systemPrompt || ''}
                onChange={(e) => handleFieldChange('objection_handler', 'systemPrompt', e.target.value)}
                rows={20}
                placeholder="Введите системный промпт"
              />
            </div>

            <div className="admin-panel-field">
              <label htmlFor="objection-user-prompt">User Prompt (шаблон запроса):</label>
              <textarea
                id="objection-user-prompt"
                className="admin-panel-textarea"
                value={editedPrompts.objection_handler?.userPrompt || ''}
                onChange={(e) => handleFieldChange('objection_handler', 'userPrompt', e.target.value)}
                rows={12}
                placeholder="Шаблон с плейсхолдерами: {objection}, {context}"
              />
              <small className="admin-panel-hint">
                Используйте плейсхолдеры: {'{objection}'}, {'{context}'}
              </small>
            </div>

            <div className="admin-panel-actions">
              <button
                className="admin-panel-reset-btn"
                onClick={() => handleReset('objection_handler')}
              >
                🔄 Сбросить к умолчанию
              </button>
              <button
                className="admin-panel-save-btn"
                onClick={() => handleSave('objection_handler')}
                disabled={saving}
              >
                {saving ? 'Сохранение...' : 'Сохранить промпты'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default AdminPanel;
