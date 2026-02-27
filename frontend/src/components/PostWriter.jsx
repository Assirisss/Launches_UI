import React, { useState, useEffect, useRef } from 'react';
import axiosInstance from '../api/axiosInstance';
import PostWriterSettings from './PostWriterSettings';
import TelegramPreview from './TelegramPreview';
import './PostWriter.css';
import { getSetting } from '../api/settings';

function PostWriter() {
  const [topic, setTopic] = useState('');
  const [meaning, setMeaning] = useState('');
  const [post, setPost] = useState('');
  const [feedback, setFeedback] = useState('');
  const [regenerating, setRegenerating] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState([]);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState(null);
  const postTextareaRef = useRef(null);

  // Загрузка настроек из API при монтировании
  useEffect(() => {
    const loadSettings = async () => {
      try {
        const loadedSettings = await getSetting('post_writer');
        if (loadedSettings) {
          setSettings(loadedSettings);
          console.log('Настройки загружены из API:', {
            hasSystemPrompt: !!loadedSettings.systemPrompt,
            systemPromptLength: loadedSettings.systemPrompt?.length || 0,
            hasPromptTemplate: !!loadedSettings.promptTemplate
          });
        } else {
          console.log('Настройки не найдены, будут использованы значения по умолчанию');
        }
      } catch (e) {
        console.error('Error loading settings from API:', e);
        console.log('Будут использованы значения по умолчанию');
      }
    };
    loadSettings();
  }, []);

  // Автоматическая подстройка высоты textarea под содержимое
  useEffect(() => {
    if (postTextareaRef.current && post) {
      postTextareaRef.current.style.height = 'auto';
      postTextareaRef.current.style.height = `${postTextareaRef.current.scrollHeight}px`;
    }
  }, [post]);

  // Обработчик изменения текста для автоматической подстройки высоты
  const handlePostChange = (e) => {
    const newValue = e.target.value;
    setPost(newValue);
    // Подстраиваем высоту после обновления DOM
    setTimeout(() => {
      if (postTextareaRef.current) {
        postTextareaRef.current.style.height = 'auto';
        postTextareaRef.current.style.height = `${postTextareaRef.current.scrollHeight}px`;
      }
    }, 0);
  };

  const addLog = (message, type = 'info') => {
    const timestamp = new Date().toLocaleTimeString('ru-RU');
    setLogs(prev => [...prev, { timestamp, message, type }]);
    console.log(`[${timestamp}] [${type.toUpperCase()}] ${message}`);
  };

  const handleSettingsSave = (newSettings) => {
    setSettings(newSettings);
  };

  const generatePost = async () => {
    if (!topic.trim()) {
      setError('Пожалуйста, введите тему поста');
      return;
    }

    setLoading(true);
    setError(null);
    setPost('');
    setLogs([]);

    addLog('Начало генерации поста...', 'info');
    addLog(`Тема поста: "${topic}"`, 'info');
    
    // Получаем настройки использования библиотеки и графа знаний из settings
    const useBooksLibrary = settings?.useBooksLibrary !== undefined ? settings.useBooksLibrary : true;
    const useKnowledgeGraph = settings?.useKnowledgeGraph !== undefined ? settings.useKnowledgeGraph : true;
    
    addLog(`Использовать библиотеку книг: ${useBooksLibrary ? 'да' : 'нет'}`, 'info');
    addLog(`Использовать граф знаний: ${useKnowledgeGraph ? 'да' : 'нет'}`, 'info');
    if (meaning.trim()) {
      addLog(`Смысл поста: "${meaning}"`, 'info');
    }

    try {
      addLog('Поиск информации об эксперте в LightRAG...', 'info');
      
      // Подготовка данных для запроса с учетом настроек
      // Используем DeepSeek API
      const requestData = {
        topic,
        meaning: meaning.trim() || undefined,
        model: 'deepseek-v3',
        api_model: 'deepseek/deepseek-chat-v3.1',
        use_books_library: useBooksLibrary,
        use_knowledge_graph: useKnowledgeGraph
      };
      
      // Добавляем Brand Voice, если включён
      if (settings?.useBrandVoice && settings?.selectedBrandVoiceId) {
        requestData.brand_voice_id = settings.selectedBrandVoiceId;
        addLog('Brand Voice: стиль будет применён к генерации', 'info');
      }

      // Добавляем кастомные промпты ТОЛЬКО если включён режим "Собственные промпты"
      if (settings?.useCustomPrompts) {
        if (settings.systemPrompt) {
          requestData.system_prompt = settings.systemPrompt;
          addLog('Используется собственный системный промпт', 'info');
        }
        if (settings.promptTemplate) {
          requestData.prompt_template = settings.promptTemplate;
          addLog('Используется собственный шаблон промпта', 'info');
        }
      }
      // Если useCustomPrompts === false, ничего не отправляем → бэкенд возьмёт из system_prompts/defaults
      
      // Логируем финальный requestData для отладки
      console.log('Request data перед отправкой:', {
        topic: requestData.topic,
        has_system_prompt: !!requestData.system_prompt,
        system_prompt_length: requestData.system_prompt?.length || 0,
        has_prompt_template: !!requestData.prompt_template,
        model: requestData.model
      });
      
      const response = await axiosInstance.post(
        '/api/v1/posts/generate',
        requestData,
        {
          timeout: 120000, // 2 минуты
        }
      );

      addLog('Информация найдена, генерация поста...', 'info');
      addLog('Пост сгенерирован успешно', 'success');

      setPost(response.data.post);
      
      // Добавляем логи из ответа сервера, если есть
      if (response.data.logs) {
        response.data.logs.forEach(log => {
          addLog(log.message, log.type || 'info');
        });
      }

    } catch (err) {
      addLog('Ошибка при генерации поста', 'error');
      
      let errorMessage = 'Неизвестная ошибка';
      
      if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу.';
      } else if (err.code === 'ECONNREFUSED' || err.message?.includes('CONNECTION_REFUSED')) {
        errorMessage = 'Сервер недоступен. Убедитесь, что сервер запущен.';
      } else if (err.response) {
        errorMessage = err.response.data?.detail || err.response.data?.message || `Ошибка сервера: ${err.response.status}`;
        
        // Добавляем логи из ошибки, если есть
        if (err.response.data?.logs) {
          err.response.data.logs.forEach(log => {
            addLog(log.message, log.type || 'error');
          });
        }
      } else if (err.message) {
        errorMessage = err.message;
      }
      
      setError(errorMessage);
      console.error('Error generating post:', err);
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = () => {
    if (post) {
      navigator.clipboard.writeText(post).then(() => {
        addLog('Пост скопирован в буфер обмена', 'success');
      }).catch(err => {
        addLog('Ошибка при копировании', 'error');
        console.error('Copy error:', err);
      });
    }
  };

  const regeneratePost = async () => {
    if (!post.trim()) {
      setError('Нет поста для перегенерации');
      return;
    }

    if (!feedback.trim()) {
      setError('Пожалуйста, введите пожелания для перегенерации');
      return;
    }

    setRegenerating(true);
    setError(null);
    const previousPost = post;

    addLog('Начало перегенерации поста...', 'info');
    addLog(`Пожелания: "${feedback}"`, 'info');

    try {
      // Подготовка данных для запроса
      // Используем DeepSeek API
      const requestData = {
        post: previousPost,
        feedback: feedback.trim(),
        model: 'deepseek-v3',
        api_model: 'deepseek/deepseek-chat-v3.1'
      };
      
      // Добавляем Brand Voice, если включён
      if (settings?.useBrandVoice && settings?.selectedBrandVoiceId) {
        requestData.brand_voice_id = settings.selectedBrandVoiceId;
        addLog('Brand Voice: стиль будет применён к перегенерации', 'info');
      }

      // Добавляем промпты для перегенерации ТОЛЬКО если включён режим "Собственные промпты"
      if (settings?.useCustomPrompts) {
        if (settings.regeneratePrompt) {
          requestData.regenerate_prompt = settings.regeneratePrompt;
          addLog('Используется собственный промпт для перегенерации', 'info');
        } else if (settings.systemPrompt) {
          requestData.system_prompt = settings.systemPrompt;
          addLog('Используется собственный системный промпт (fallback)', 'info');
        }
        if (settings.regenerateTemplate) {
          requestData.regenerate_template = settings.regenerateTemplate;
          addLog('Используется собственный шаблон для перегенерации', 'info');
        }
      }
      
      const response = await axiosInstance.post(
        '/api/v1/posts/regenerate',
        requestData,
        {
          timeout: 120000, // 2 минуты
        }
      );

      addLog('Пост перегенерирован успешно', 'success');
      setPost(response.data.post);
      
      // Добавляем логи из ответа сервера, если есть
      if (response.data.logs) {
        response.data.logs.forEach(log => {
          addLog(log.message, log.type || 'info');
        });
      }

    } catch (err) {
      addLog('Ошибка при перегенерации поста', 'error');
      
      let errorMessage = 'Неизвестная ошибка';
      
      if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу.';
      } else if (err.code === 'ECONNREFUSED' || err.message?.includes('CONNECTION_REFUSED')) {
        errorMessage = 'Сервер недоступен. Убедитесь, что сервер запущен.';
      } else if (err.response) {
        errorMessage = err.response.data?.detail || err.response.data?.message || `Ошибка сервера: ${err.response.status}`;
        
        // Добавляем логи из ошибки, если есть
        if (err.response.data?.logs) {
          err.response.data.logs.forEach(log => {
            addLog(log.message, log.type || 'error');
          });
        }
      } else if (err.message) {
        errorMessage = err.message;
      }
      
      setError(errorMessage);
      console.error('Error regenerating post:', err);
    } finally {
      setRegenerating(false);
    }
  };

  const clearAll = () => {
    setTopic('');
    setMeaning('');
    setPost('');
    setFeedback('');
    setError(null);
    setLogs([]);
  };


  return (
    <div className="post-writer">
      <div className="post-writer-header">
        <div className="header-content">
          <div>
            <h2>✍️ Написание поста</h2>
          </div>
          <button
            className="settings-btn"
            onClick={() => setSettingsOpen(true)}
            title="Настройки"
          >
            ⚙️ Настройки
          </button>
        </div>
      </div>

      <div className="post-writer-content">
        <div className="input-section">
          <label htmlFor="topic-input">
            Тема поста:
          </label>
          <textarea
            id="topic-input"
            className="topic-input"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Автоматизация бизнес-процессов"
            disabled={loading}
            rows={3}
          />
          <label htmlFor="meaning-input">
            Смысл поста (опционально):
          </label>
          <textarea
            id="meaning-input"
            className="topic-input"
            value={meaning}
            onChange={(e) => setMeaning(e.target.value)}
            placeholder="Показать, как AI ускоряет работу"
            disabled={loading}
            rows={3}
          />
          <button
            className="generate-btn"
            onClick={generatePost}
            disabled={loading || regenerating || !topic.trim()}
          >
            {loading ? '⏳ Генерация...' : '🚀 Сгенерировать пост'}
          </button>
        </div>

        {error && (
          <div className="error-message">
            ⚠️ {error}
          </div>
        )}

        {loading && (
          <div className="loading-indicator">
            <div className="spinner"></div>
            <span>Генерация поста...</span>
          </div>
        )}

        {post && (
          <div className="output-section">
            <div className="output-header">
              <h3>Сгенерированный пост:</h3>
              <div className="output-actions">
                <button
                  className="copy-btn"
                  onClick={copyToClipboard}
                  title="Копировать в буфер обмена"
                >
                  📋 Копировать
                </button>
                <span className="char-count">
                  {post.length} / 1024 символов
                </span>
              </div>
            </div>
            <div className="post-output-wrapper">
              <div className="post-output-left">
                <label>Текст поста:</label>
                <textarea
                  ref={postTextareaRef}
                  className="post-output"
                  value={post}
                  onChange={handlePostChange}
                />
              </div>
              <div className="post-output-right">
                <label>Предпросмотр Telegram</label>
                <TelegramPreview text={post} />
              </div>
            </div>
          </div>
        )}

        {post && (
          <div className="regenerate-section">
            <label htmlFor="feedback-input">
              Пожелания для перегенерации:
            </label>
            <textarea
              id="feedback-input"
              className="feedback-input"
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder="Опишите, что нужно изменить в посте (например: 'Сделай более эмоциональным', 'Добавь больше примеров', 'Сократи текст')"
              disabled={regenerating}
              rows={3}
            />
            <button
              className="regenerate-btn"
              onClick={regeneratePost}
              disabled={regenerating || !feedback.trim() || !post.trim()}
            >
              {regenerating ? '⏳ Перегенерация...' : '🔄 Перегенерировать пост'}
            </button>

            {regenerating && (
              <div className="loading-indicator">
                <div className="spinner"></div>
                <span>Перегенерация поста...</span>
              </div>
            )}
          </div>
        )}

        {logs.length > 0 && settings && settings.showLogs !== false && (
          <div className="logs-section">
            <div className="logs-header">
              <h3>Логи процесса:</h3>
              <button
                className="clear-btn"
                onClick={() => setLogs([])}
                title="Очистить логи"
              >
                🗑️ Очистить
              </button>
            </div>
            <div className="logs-container">
              {logs.map((log, index) => (
                <div key={index} className={`log-entry log-${log.type}`}>
                  <span className="log-time">{log.timestamp}</span>
                  <span className="log-message">{log.message}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {(topic || post || logs.length > 0) && (
          <div className="actions-section">
            <button
              className="clear-all-btn"
              onClick={clearAll}
            >
              🗑️ Очистить всё
            </button>
          </div>
        )}
      </div>

      <PostWriterSettings
        isOpen={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSave={handleSettingsSave}
      />
    </div>
  );
}

export default PostWriter;

