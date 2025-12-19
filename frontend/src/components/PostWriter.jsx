import React, { useState, useEffect } from 'react';
import axios from 'axios';
import PostWriterSettings from './PostWriterSettings';
import './PostWriter.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const STORAGE_KEY = 'postWriterSettings';

function PostWriter() {
  const [topic, setTopic] = useState('');
  const [meaning, setMeaning] = useState('');
  const [post, setPost] = useState('');
  const [model, setModel] = useState('gpt-4o');
  const [useBooksLibrary, setUseBooksLibrary] = useState(true); // По умолчанию включено
  const [useKnowledgeGraph, setUseKnowledgeGraph] = useState(true); // По умолчанию включено
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState([]);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState(null);
  const [availableModels, setAvailableModels] = useState([
    { value: 'gpt-4o', label: 'OpenAI: GPT-4o', cost: '≈ $0.003 за пост' },
    { value: 'gpt-4o-mini', label: 'OpenAI: GPT-4o Mini', cost: '≈ $0.001 за пост' },
    { value: 'gpt-4.1', label: 'OpenAI: GPT-4.1', cost: '≈ $0.002 за пост' },
    { value: 'claude-sonnet-4', label: 'Claude Sonnet 4', cost: '≈ $0.003 за пост' },
    { value: 'claude-opus-4', label: 'Claude Opus 4', cost: '≈ $0.015 за пост' },
    { value: 'deepseek-v3', label: 'DeepSeek V3', cost: '≈ $0.001 за пост' },
  ]);

  // Загрузка настроек из localStorage при монтировании
  useEffect(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {
      try {
        const loadedSettings = JSON.parse(saved);
        setSettings(loadedSettings);
        console.log('Настройки загружены из localStorage:', {
          hasSystemPrompt: !!loadedSettings.systemPrompt,
          systemPromptLength: loadedSettings.systemPrompt?.length || 0,
          hasPromptTemplate: !!loadedSettings.promptTemplate,
          modelsCount: loadedSettings.availableModels?.length || 0
        });
        
        // Обновляем список доступных моделей (только видимые)
        if (loadedSettings.availableModels) {
          const visibleModels = loadedSettings.availableModels
            .filter(m => m.visible)
            .map(m => ({
              value: m.value,
              label: m.label,
              cost: m.cost
            }));
          if (visibleModels.length > 0) {
            setAvailableModels(visibleModels);
            // Если текущая модель не видна, переключаемся на первую видимую
            if (!visibleModels.find(m => m.value === model)) {
              setModel(visibleModels[0].value);
            }
          }
        }
      } catch (e) {
        console.error('Error loading settings:', e);
      }
    } else {
      console.log('Настройки не найдены в localStorage, будут использованы значения по умолчанию');
    }
  }, []);

  const addLog = (message, type = 'info') => {
    const timestamp = new Date().toLocaleTimeString('ru-RU');
    setLogs(prev => [...prev, { timestamp, message, type }]);
    console.log(`[${timestamp}] [${type.toUpperCase()}] ${message}`);
  };

  const handleSettingsSave = (newSettings) => {
    setSettings(newSettings);
    
    // Обновляем список доступных моделей
    if (newSettings.availableModels) {
      const visibleModels = newSettings.availableModels
        .filter(m => m.visible)
        .map(m => ({
          value: m.value,
          label: m.label,
          cost: m.cost
        }));
      if (visibleModels.length > 0) {
        setAvailableModels(visibleModels);
        // Если текущая модель не видна, переключаемся на первую видимую
        if (!visibleModels.find(m => m.value === model)) {
          setModel(visibleModels[0].value);
        }
      }
    }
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
    addLog(`Модель: ${model}`, 'info');
    addLog(`Использовать библиотеку книг: ${useBooksLibrary ? 'да' : 'нет'}`, 'info');
    addLog(`Использовать граф знаний: ${useKnowledgeGraph ? 'да' : 'нет'}`, 'info');
    if (meaning.trim()) {
      addLog(`Смысл поста: "${meaning}"`, 'info');
    }

    try {
      addLog('Поиск информации об эксперте в LightRAG...', 'info');
      
      // Подготовка данных для запроса с учетом настроек
      const requestData = {
        topic,
        meaning: meaning.trim() || undefined,
        model,
        use_books_library: useBooksLibrary,
        use_knowledge_graph: useKnowledgeGraph
      };
      
      // Находим выбранную модель в настройках для получения apiModel
      if (settings && settings.availableModels) {
        const selectedModelConfig = settings.availableModels.find(m => m.value === model);
        if (selectedModelConfig && selectedModelConfig.apiModel) {
          // Отправляем apiModel как часть данных модели
          requestData.api_model = selectedModelConfig.apiModel;
        }
      }
      
      // Добавляем кастомные промпты из настроек, если они есть
      if (settings) {
        if (settings.systemPrompt) {
          requestData.system_prompt = settings.systemPrompt;
          addLog('Используется кастомный системный промпт из настроек', 'info');
          addLog(`Длина системного промпта: ${settings.systemPrompt.length} символов`, 'info');
          addLog(`Первые 100 символов: ${settings.systemPrompt.substring(0, 100)}...`, 'info');
        } else {
          addLog('ВНИМАНИЕ: settings.systemPrompt отсутствует!', 'error');
        }
        if (settings.promptTemplate) {
          requestData.prompt_template = settings.promptTemplate;
          addLog('Используется кастомный шаблон промпта из настроек', 'info');
        }
      } else {
        addLog('Настройки не загружены, используются значения по умолчанию', 'info');
      }
      
      // Логируем финальный requestData для отладки
      console.log('Request data перед отправкой:', {
        topic: requestData.topic,
        has_system_prompt: !!requestData.system_prompt,
        system_prompt_length: requestData.system_prompt?.length || 0,
        has_prompt_template: !!requestData.prompt_template,
        model: requestData.model
      });
      
      const response = await axios.post(
        `${API_BASE_URL}/api/v1/posts/generate`,
        requestData,
        {
          timeout: 120000, // 2 минуты
          onDownloadProgress: (progressEvent) => {
            // Можно добавить прогресс, если нужно
          }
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

  const clearAll = () => {
    setTopic('');
    setMeaning('');
    setPost('');
    setModel('gpt-4o');
    setUseBooksLibrary(true);
    setUseKnowledgeGraph(true);
    setError(null);
    setLogs([]);
  };


  return (
    <div className="post-writer">
      <div className="post-writer-header">
        <div className="header-content">
          <div>
            <h2>✍️ Написание поста</h2>
            <p>Генерация поста для Telegram на основе информации из LightRAG</p>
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
          <div className="model-row">
            <div className="model-select">
              <label htmlFor="model-select">Модель:</label>
              <select
                id="model-select"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                disabled={loading}
              >
                {availableModels.map(opt => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>
            <div className="model-cost">
              {availableModels.find(m => m.value === model)?.cost}
            </div>
            <div className="checkboxes-container">
              <div className="checkbox-inline">
                <label htmlFor="use-books-library" className="checkbox-label">
                  <input
                    id="use-books-library"
                    type="checkbox"
                    checked={useBooksLibrary}
                    onChange={(e) => setUseBooksLibrary(e.target.checked)}
                    disabled={loading}
                  />
                  <span>📚 Использовать библиотеку книг по написанию постов</span>
                </label>
              </div>
              <div className="checkbox-inline">
                <label htmlFor="use-knowledge-graph" className="checkbox-label">
                  <input
                    id="use-knowledge-graph"
                    type="checkbox"
                    checked={useKnowledgeGraph}
                    onChange={(e) => setUseKnowledgeGraph(e.target.checked)}
                    disabled={loading}
                  />
                  <span>🕸️ Использовать граф знаний</span>
                </label>
              </div>
            </div>
          </div>
          <textarea
            id="topic-input"
            className="topic-input"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Введите тему поста (например: 'Автоматизация бизнес-процессов')"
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
            placeholder="Опишите, какой смысл вы хотите раскрыть в посте (например: 'Показать, как автоматизация помогает сократить время выполнения задач и повысить эффективность')"
            disabled={loading}
            rows={3}
          />
          <button
            className="generate-btn"
            onClick={generatePost}
            disabled={loading || !topic.trim()}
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
            <div className="spinner">⟳</div>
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
            <textarea
              className="post-output"
              value={post}
              readOnly
              rows={10}
            />
          </div>
        )}

        {logs.length > 0 && (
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

