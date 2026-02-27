import React, { useState, useEffect } from 'react';
import './PostWriter.css';
import { getSetting, saveSetting, deleteSetting } from '../api/settings';
import { brandVoiceAPI } from '../api/brandVoice';

function PostWriterSettings({ isOpen, onClose, onSave }) {
  const [useCustomPrompts, setUseCustomPrompts] = useState(false);
  const [systemPrompt, setSystemPrompt] = useState('');
  const [promptTemplate, setPromptTemplate] = useState('');
  const [regeneratePrompt, setRegeneratePrompt] = useState('');
  const [regenerateTemplate, setRegenerateTemplate] = useState('');
  const [showLogs, setShowLogs] = useState(true);
  const [useBooksLibrary, setUseBooksLibrary] = useState(true);
  const [useKnowledgeGraph, setUseKnowledgeGraph] = useState(true);
  const [useBrandVoice, setUseBrandVoice] = useState(false);
  const [selectedBrandVoiceId, setSelectedBrandVoiceId] = useState('');
  const [brandVoices, setBrandVoices] = useState([]);
  const [brandVoicesLoading, setBrandVoicesLoading] = useState(false);
  const [errors, setErrors] = useState({});
  const [expandedSections, setExpandedSections] = useState({
    systemPrompt: false,
    promptTemplate: false,
    regeneratePrompt: false,
    regenerateTemplate: false,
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
      const userSettings = await getSetting('post_writer');

      if (userSettings) {
        // Migration: if has systemPrompt but no useCustomPrompts flag, assume custom
        if (userSettings.systemPrompt && userSettings.useCustomPrompts === undefined) {
          setUseCustomPrompts(true);
        } else {
          setUseCustomPrompts(userSettings.useCustomPrompts || false);
        }
        setSystemPrompt(userSettings.systemPrompt || '');
        setPromptTemplate(userSettings.promptTemplate || '');
        setRegeneratePrompt(userSettings.regeneratePrompt || '');
        setRegenerateTemplate(userSettings.regenerateTemplate || '');
        if (userSettings.showLogs !== undefined) setShowLogs(userSettings.showLogs);
        if (userSettings.useBooksLibrary !== undefined) setUseBooksLibrary(userSettings.useBooksLibrary);
        if (userSettings.useKnowledgeGraph !== undefined) setUseKnowledgeGraph(userSettings.useKnowledgeGraph);
        if (userSettings.useBrandVoice !== undefined) setUseBrandVoice(userSettings.useBrandVoice);
        if (userSettings.selectedBrandVoiceId) setSelectedBrandVoiceId(userSettings.selectedBrandVoiceId);
      } else {
        // No settings saved yet - defaults
        setUseCustomPrompts(false);
        setSystemPrompt('');
        setPromptTemplate('');
        setRegeneratePrompt('');
        setRegenerateTemplate('');
        setShowLogs(true);
        setUseBooksLibrary(true);
        setUseKnowledgeGraph(true);
        setUseBrandVoice(false);
        setSelectedBrandVoiceId('');
      }
    } catch (e) {
      console.error('Error loading post writer settings:', e);
      setUseCustomPrompts(false);
      setSystemPrompt('');
      setPromptTemplate('');
      setRegeneratePrompt('');
      setRegenerateTemplate('');
      setShowLogs(true);
      setUseBooksLibrary(true);
      setUseKnowledgeGraph(true);
      setUseBrandVoice(false);
      setSelectedBrandVoiceId('');
    }
  };

  // Загрузка списка Brand Voice профилей
  const loadBrandVoices = async () => {
    setBrandVoicesLoading(true);
    try {
      const data = await brandVoiceAPI.getAll();
      setBrandVoices(data || []);
    } catch (e) {
      console.error('Error loading brand voices:', e);
      setBrandVoices([]);
    } finally {
      setBrandVoicesLoading(false);
    }
  };

  // Загрузка настроек при открытии
  useEffect(() => {
    if (isOpen) {
      loadSettings();
      loadBrandVoices();
    }
  }, [isOpen]);

  const validate = () => {
    const newErrors = {};

    if (useCustomPrompts) {
      if (!systemPrompt || !systemPrompt.trim()) {
        newErrors.systemPrompt = 'Системный промпт не может быть пустым';
      }
      if (promptTemplate && !promptTemplate.includes('{topic}')) {
        newErrors.promptTemplate = 'Шаблон должен содержать плейсхолдер {topic}';
      }
      if (promptTemplate && !promptTemplate.includes('{context}')) {
        if (newErrors.promptTemplate) {
          newErrors.promptTemplate += ' и {context}';
        } else {
          newErrors.promptTemplate = 'Шаблон должен содержать плейсхолдер {context}';
        }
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
      promptTemplate,
      regeneratePrompt,
      regenerateTemplate,
      showLogs,
      useBooksLibrary,
      useKnowledgeGraph,
      useBrandVoice,
      selectedBrandVoiceId: useBrandVoice ? selectedBrandVoiceId : '',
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
      await deleteSetting('post_writer');
      setUseCustomPrompts(false);
      setSystemPrompt('');
      setPromptTemplate('');
      setRegeneratePrompt('');
      setRegenerateTemplate('');
      setShowLogs(true);
      setUseBooksLibrary(true);
      setUseKnowledgeGraph(true);
      setUseBrandVoice(false);
      setSelectedBrandVoiceId('');
    } catch (e) {
      console.error('Error deleting post_writer settings:', e);
      setUseCustomPrompts(false);
      setSystemPrompt('');
      setPromptTemplate('');
      setRegeneratePrompt('');
      setRegenerateTemplate('');
      setShowLogs(true);
      setUseBooksLibrary(true);
      setUseKnowledgeGraph(true);
      setUseBrandVoice(false);
      setSelectedBrandVoiceId('');
    }
    setErrors({});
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
            </>
          )}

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

          {/* Brand Voice Toggle */}
          <div className="settings-section">
            <label htmlFor="use-brand-voice" className="checkbox-label" style={{ display: 'flex', alignItems: 'center', gap: '10px', cursor: 'pointer' }}>
              <input
                id="use-brand-voice"
                type="checkbox"
                checked={useBrandVoice}
                onChange={(e) => {
                  setUseBrandVoice(e.target.checked);
                  if (!e.target.checked) setSelectedBrandVoiceId('');
                }}
              />
              <span>🎨 Использовать Style of Voice</span>
            </label>
            {useBrandVoice && (
              <div style={{ marginTop: '8px', marginLeft: '28px' }}>
                {brandVoicesLoading ? (
                  <span style={{ color: '#888', fontSize: '14px' }}>Загрузка профилей...</span>
                ) : brandVoices.length === 0 ? (
                  <span style={{ color: '#888', fontSize: '14px' }}>Нет сохранённых профилей. Создайте профиль в разделе «Style of Voice».</span>
                ) : (
                  <select
                    value={selectedBrandVoiceId}
                    onChange={(e) => setSelectedBrandVoiceId(e.target.value)}
                    style={{
                      width: '100%',
                      padding: '8px 12px',
                      borderRadius: '8px',
                      border: '1px solid rgba(255,255,255,0.15)',
                      background: 'rgba(255,255,255,0.05)',
                      color: '#fff',
                      fontSize: '14px',
                    }}
                  >
                    <option value="">— Выберите профиль —</option>
                    {brandVoices.map(bv => (
                      <option key={bv.id} value={bv.id}>{bv.name}</option>
                    ))}
                  </select>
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

