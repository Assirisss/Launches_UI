import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import ObjectionHandlerSettings from './ObjectionHandlerSettings';
import TelegramPreview from './TelegramPreview';
import './ObjectionHandler.css';
import { getSetting } from '../api/settings';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

function ObjectionHandler() {
  const navigate = useNavigate();
  const [objection, setObjection] = useState('');
  const [response, setResponse] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [searchResults, setSearchResults] = useState([]);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState(null);
  const responseTextareaRef = useRef(null);

  // Загрузка настроек из API при монтировании
  useEffect(() => {
    const loadSettings = async () => {
      try {
        const loadedSettings = await getSetting('objection_handler');
        if (loadedSettings) {
          setSettings(loadedSettings);
          console.log('Настройки загружены из API (objection_handler)');
        }
      } catch (e) {
        console.error('Error loading settings from API:', e);
      }
    };
    loadSettings();
  }, []);

  // Автоматическая подстройка высоты textarea под содержимое
  useEffect(() => {
    if (responseTextareaRef.current && response) {
      responseTextareaRef.current.style.height = 'auto';
      responseTextareaRef.current.style.height = `${responseTextareaRef.current.scrollHeight}px`;
    }
  }, [response]);

  // Обработчик изменения текста ответа для автоматической подстройки высоты
  const handleResponseChange = (e) => {
    const newValue = e.target.value;
    setResponse(newValue);
    setTimeout(() => {
      if (responseTextareaRef.current) {
        responseTextareaRef.current.style.height = 'auto';
        responseTextareaRef.current.style.height = `${responseTextareaRef.current.scrollHeight}px`;
      }
    }, 0);
  };

  const handleSettingsSave = (newSettings) => {
    setSettings(newSettings);
  };

  const handleProcess = async () => {
    if (!objection.trim()) {
      setError('Пожалуйста, введите возражение');
      return;
    }

    setLoading(true);
    setError(null);
    setResponse('');
    setSearchResults([]);

    try {
      // Подготовка данных для запроса
      const requestData = {
        objection: objection.trim()
      };

      // Добавляем кастомные промпты из настроек, если они есть
      if (settings) {
        if (settings.systemPrompt) {
          requestData.system_prompt = settings.systemPrompt;
        }
        if (settings.userPrompt) {
          requestData.user_prompt = settings.userPrompt;
        }
        // Добавляем флаг использования библиотеки (по умолчанию true)
        requestData.use_books_library = settings.useBooksLibrary !== undefined ? settings.useBooksLibrary : true;
      } else {
        // Если настроек нет, используем библиотеку по умолчанию
        requestData.use_books_library = true;
      }

      // Call the backend to process the objection with RAG
      const result = await axios.post(
        `${API_BASE_URL}/api/v1/objections/process`,
        requestData,
        { timeout: 60000 }
      );

      setResponse(result.data.response);
      if (result.data.search_results) {
        setSearchResults(result.data.search_results);
      }
    } catch (err) {
      console.error('Error processing objection:', err);
      let errorMessage = 'Ошибка обработки возражения';

      if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу.';
      } else if (err.response) {
        errorMessage = err.response.data?.detail || err.response.data?.message || `Ошибка сервера: ${err.response.status}`;
      } else if (err.message) {
        errorMessage = err.message;
      }

      setError(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = () => {
    if (response) {
      navigator.clipboard.writeText(response);
    }
  };

  const handleClear = () => {
    setObjection('');
    setResponse('');
    setError(null);
    setSearchResults([]);
  };

  return (
    <div className="objection-handler">
      <div className="objection-header">
        <div className="header-content">
          <div className="header-left">
            <button className="objection-back-button" onClick={() => navigate('/expert-selection')}>
              ← Назад
            </button>
            <div>
              <h2>💬 Отработка возражений</h2>
              <p className="objection-description">
                Вставьте возражение эксперта, и AI поможет составить ответ на основе библиотеки книг
              </p>
            </div>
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

      <div className="objection-content">
        <div className="objection-input-section">
          <label htmlFor="objection-input">Возражение эксперта:</label>
          <textarea
            id="objection-input"
            value={objection}
            onChange={(e) => setObjection(e.target.value)}
            placeholder="Вставьте сюда возражение от эксперта..."
            rows={6}
            disabled={loading}
          />
          <div className="objection-actions">
            <button
              className="process-btn"
              onClick={handleProcess}
              disabled={loading || !objection.trim()}
            >
              {loading ? '⏳ Обработка...' : '✨ Отработать возражение'}
            </button>
            {(objection || response) && (
              <button className="clear-btn" onClick={handleClear} disabled={loading}>
                🗑️ Очистить
              </button>
            )}
          </div>
        </div>

        {error && (
          <div className="error-section">
            <div className="error-icon">⚠️</div>
            <div className="error-message">{error}</div>
          </div>
        )}

        {loading && (
          <div className="loading-section">
            <div className="loading-spinner"></div>
            <p>Анализирую возражение и подбираю лучший ответ...</p>
          </div>
        )}

        {response && !loading && (
          <div className="response-section">
            <div className="response-header">
              <h3>📝 Рекомендуемый ответ:</h3>
              <div className="response-actions">
                <button className="copy-btn" onClick={handleCopy} title="Скопировать ответ">
                  📋 Копировать
                </button>
                <span className="char-count">
                  {response.length} символов
                </span>
              </div>
            </div>
            <div className="response-output-wrapper">
              <div className="response-output-left">
                <label>Текст ответа:</label>
                <textarea
                  ref={responseTextareaRef}
                  className="response-textarea"
                  value={response}
                  onChange={handleResponseChange}
                />
              </div>
              <div className="response-output-right">
                <label>Предпросмотр Telegram</label>
                <TelegramPreview text={response} />
              </div>
            </div>
          </div>
        )}

      </div>

      <ObjectionHandlerSettings
        isOpen={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSave={handleSettingsSave}
      />
    </div>
  );
}

export default ObjectionHandler;
