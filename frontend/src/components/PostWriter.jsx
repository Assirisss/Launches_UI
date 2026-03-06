import React, { useState, useEffect, useRef, useCallback } from 'react';
import axiosInstance from '../api/axiosInstance';
import PostWriterSettings from './PostWriterSettings';
import TelegramPreview from './TelegramPreview';
import './PostWriter.css';
import { getSetting } from '../api/settings';

const WS_BASE_URL = import.meta.env.VITE_WS_URL ||
  `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;

const STAGE_LABELS = {
  stage_qdrant_search: 'Поиск в библиотеке книг',
  stage_lightrag_query: 'Запрос к графу знаний',
  stage_context_assembly: 'Составление контекста',
  stage_llm_generation: 'Генерация поста',
};

function PostWriter() {
  const [topic, setTopic] = useState('');
  const [meaning, setMeaning] = useState('');
  const [post, setPost] = useState('');
  const [feedback, setFeedback] = useState('');
  const [regenerating, setRegenerating] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState(null);
  const [currentStage, setCurrentStage] = useState(null);
  const [progressPercent, setProgressPercent] = useState(0);
  const [taskId, setTaskId] = useState(null);
  const postTextareaRef = useRef(null);
  const wsRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  // Cleanup WS on unmount
  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, []);

  const cleanupTask = useCallback(() => {
    setTaskId(null);
    sessionStorage.removeItem('post_task_id');
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    reconnectAttemptsRef.current = 0;
  }, []);

  const connectWebSocket = useCallback((tid, isRegenerate = false) => {
    if (wsRef.current) {
      wsRef.current.close();
    }

    const url = `${WS_BASE_URL}/api/v1/posts/ws/${tid}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      reconnectAttemptsRef.current = 0;
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.type === 'progress') {
        setCurrentStage(data.stage);
        setProgressPercent(data.progress_percent || 0);
      } else if (data.type === 'completed') {
        setPost(data.result.post);
        setLoading(false);
        setRegenerating(false);
        setCurrentStage(null);
        setProgressPercent(100);
        cleanupTask();
      } else if (data.type === 'error') {
        setError(data.error || 'Ошибка генерации');
        setLoading(false);
        setRegenerating(false);
        setCurrentStage(null);
        cleanupTask();
      } else if (data.type === 'cancelled') {
        setLoading(false);
        setRegenerating(false);
        setCurrentStage(null);
        cleanupTask();
      }
    };

    ws.onclose = (event) => {
      if (event.code === 1008) {
        // Task not found — no reconnect
        cleanupTask();
        return;
      }
      // Auto-reconnect if task is still in progress
      const currentTaskId = sessionStorage.getItem('post_task_id');
      if (currentTaskId && reconnectAttemptsRef.current < 5) {
        reconnectAttemptsRef.current += 1;
        const delay = Math.min(1000 * Math.pow(2, reconnectAttemptsRef.current - 1), 10000);
        setTimeout(() => {
          connectWebSocket(currentTaskId, isRegenerate);
        }, delay);
      }
    };

    ws.onerror = () => {
      // onclose will handle reconnection
    };
  }, [cleanupTask]);

  // Restore task on mount from sessionStorage
  useEffect(() => {
    const savedTaskId = sessionStorage.getItem('post_task_id');
    if (!savedTaskId) return;

    const restoreTask = async () => {
      try {
        const response = await axiosInstance.get(`/api/v1/posts/status/${savedTaskId}`);
        const { status, result } = response.data;

        if (status === 'completed' && result) {
          setPost(result.post);
          sessionStorage.removeItem('post_task_id');
        } else if (status === 'processing' || status === 'pending') {
          setTaskId(savedTaskId);
          setLoading(true);
          if (response.data.stage) setCurrentStage(response.data.stage);
          if (response.data.progress_percent) setProgressPercent(response.data.progress_percent);
          connectWebSocket(savedTaskId);
        } else {
          // failed / cancelled / unknown
          sessionStorage.removeItem('post_task_id');
        }
      } catch (err) {
        // Task not found or expired
        sessionStorage.removeItem('post_task_id');
      }
    };

    restoreTask();
  }, [connectWebSocket]);

  // Load settings from API
  useEffect(() => {
    const loadSettings = async () => {
      try {
        const loadedSettings = await getSetting('post_writer');
        if (loadedSettings) {
          setSettings(loadedSettings);
        }
      } catch (e) {
        console.error('Error loading settings from API:', e);
      }
    };
    loadSettings();
  }, []);

  // Auto-resize post textarea
  useEffect(() => {
    if (postTextareaRef.current && post) {
      postTextareaRef.current.style.height = 'auto';
      postTextareaRef.current.style.height = `${postTextareaRef.current.scrollHeight}px`;
    }
  }, [post]);

  const handlePostChange = (e) => {
    const newValue = e.target.value;
    setPost(newValue);
    setTimeout(() => {
      if (postTextareaRef.current) {
        postTextareaRef.current.style.height = 'auto';
        postTextareaRef.current.style.height = `${postTextareaRef.current.scrollHeight}px`;
      }
    }, 0);
  };

  const handleSettingsSave = (newSettings) => {
    setSettings(newSettings);
  };

  const cancelGeneration = useCallback(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ action: 'cancel' }));
    }
    setLoading(false);
    setRegenerating(false);
    setCurrentStage(null);
    cleanupTask();
  }, [cleanupTask]);

  const generatePost = async () => {
    if (!topic.trim()) {
      setError('Пожалуйста, введите тему поста');
      return;
    }

    setLoading(true);
    setError(null);
    setPost('');
    setCurrentStage(null);
    setProgressPercent(0);

    const useBooksLibrary = settings?.useBooksLibrary !== undefined ? settings.useBooksLibrary : true;
    const useKnowledgeGraph = settings?.useKnowledgeGraph !== undefined ? settings.useKnowledgeGraph : true;

    try {
      const requestData = {
        topic,
        meaning: meaning.trim() || undefined,
        model: 'deepseek-v3',
        api_model: 'deepseek/deepseek-chat-v3.1',
        use_books_library: useBooksLibrary,
        use_knowledge_graph: useKnowledgeGraph,
      };

      if (settings?.useBrandVoice && settings?.selectedBrandVoiceId) {
        requestData.brand_voice_id = settings.selectedBrandVoiceId;
      }

      if (settings?.useCustomPrompts) {
        if (settings.systemPrompt) requestData.system_prompt = settings.systemPrompt;
        if (settings.promptTemplate) requestData.prompt_template = settings.promptTemplate;
      }

      const response = await axiosInstance.post('/api/v1/posts/generate/start', requestData);
      const { task_id } = response.data;

      setTaskId(task_id);
      sessionStorage.setItem('post_task_id', task_id);
      connectWebSocket(task_id);
    } catch (err) {
      let errorMessage = 'Неизвестная ошибка';
      if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу.';
      } else if (err.response) {
        errorMessage = err.response.data?.detail || `Ошибка сервера: ${err.response.status}`;
      } else if (err.message) {
        errorMessage = err.message;
      }
      setError(errorMessage);
      setLoading(false);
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
    setCurrentStage(null);
    setProgressPercent(0);

    try {
      const requestData = {
        post,
        feedback: feedback.trim(),
        model: 'deepseek-v3',
        api_model: 'deepseek/deepseek-chat-v3.1',
      };

      if (settings?.useBrandVoice && settings?.selectedBrandVoiceId) {
        requestData.brand_voice_id = settings.selectedBrandVoiceId;
      }

      if (settings?.useCustomPrompts) {
        if (settings.regeneratePrompt) {
          requestData.regenerate_prompt = settings.regeneratePrompt;
        } else if (settings.systemPrompt) {
          requestData.system_prompt = settings.systemPrompt;
        }
        if (settings.regenerateTemplate) {
          requestData.regenerate_template = settings.regenerateTemplate;
        }
      }

      const response = await axiosInstance.post('/api/v1/posts/regenerate/start', requestData);
      const { task_id } = response.data;

      setTaskId(task_id);
      sessionStorage.setItem('post_task_id', task_id);
      connectWebSocket(task_id, true);
    } catch (err) {
      let errorMessage = 'Неизвестная ошибка';
      if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу.';
      } else if (err.response) {
        errorMessage = err.response.data?.detail || `Ошибка сервера: ${err.response.status}`;
      } else if (err.message) {
        errorMessage = err.message;
      }
      setError(errorMessage);
      setRegenerating(false);
    }
  };

  const copyToClipboard = () => {
    if (post) {
      navigator.clipboard.writeText(post).catch(err => {
        console.error('Copy error:', err);
      });
    }
  };

  const clearAll = () => {
    cancelGeneration();
    setTopic('');
    setMeaning('');
    setPost('');
    setFeedback('');
    setError(null);
    setCurrentStage(null);
    setProgressPercent(0);
  };

  const isProcessing = loading || regenerating;
  const stageLabel = currentStage ? (STAGE_LABELS[currentStage] || currentStage) : 'Подготовка...';

  return (
    <div className="post-writer">
      <div className="post-writer-header">
        <div className="header-content">
          <div>
            <h2>Написание поста</h2>
          </div>
          <button
            className="settings-btn"
            onClick={() => setSettingsOpen(true)}
            title="Настройки"
          >
            Настройки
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
            disabled={isProcessing}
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
            disabled={isProcessing}
            rows={3}
          />
          <div className="generate-actions">
            <button
              className="generate-btn"
              onClick={generatePost}
              disabled={isProcessing || !topic.trim()}
            >
              {loading ? 'Генерация...' : 'Сгенерировать пост'}
            </button>
            {isProcessing && (
              <button className="cancel-btn" onClick={cancelGeneration}>
                Отменить
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

        {isProcessing && (
          <div className="loading-indicator">
            <div className="progress-info">
              <div className="spinner"></div>
              <span className="stage-label">{stageLabel}</span>
              <span className="progress-percent">{progressPercent}%</span>
            </div>
            <div className="progress-bar-track">
              <div
                className="progress-bar-fill"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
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
                  Копировать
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
            <div className="generate-actions">
              <button
                className="regenerate-btn"
                onClick={regeneratePost}
                disabled={regenerating || !feedback.trim() || !post.trim()}
              >
                {regenerating ? 'Перегенерация...' : 'Перегенерировать пост'}
              </button>
              {regenerating && (
                <button className="cancel-btn" onClick={cancelGeneration}>
                  Отменить
                </button>
              )}
            </div>
          </div>
        )}

        {(topic || post) && (
          <div className="actions-section">
            <button
              className="clear-all-btn"
              onClick={clearAll}
            >
              Очистить всё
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
