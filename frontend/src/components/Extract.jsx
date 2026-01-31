import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import './Extract.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

function Extract() {
  const [file, setFile] = useState(null);
  const [extractType, setExtractType] = useState('expert');
  const [result, setResult] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [progress, setProgress] = useState(0);
  const [progressMessage, setProgressMessage] = useState('');
  const [taskId, setTaskId] = useState(null);

  const wsRef = useRef(null);

  // Восстановление задачи при загрузке
  useEffect(() => {
    const savedTaskId = localStorage.getItem('extract_task_id');
    if (savedTaskId) {
      setTaskId(savedTaskId);
      setLoading(true);
      connectWebSocket(savedTaskId);
    }
  }, []);

  const connectWebSocket = (id) => {
    // Закрываем предыдущее соединение
    if (wsRef.current) {
      wsRef.current.close();
    }

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/api/v1/extract/ws/${id}`;

    const ws = new WebSocket(wsUrl);

    ws.onopen = () => {
      console.log('WebSocket connected for extract task:', id);
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      console.log('WebSocket message:', data);

      if (data.type === 'progress') {
        setProgress(data.progress_percent);
        setProgressMessage(data.message || '');
      } else if (data.type === 'completed') {
        setProgress(100);
        setResult(data.result);
        setLoading(false);
        setProgressMessage('');
        localStorage.removeItem('extract_task_id');
        ws.close();
      } else if (data.type === 'error') {
        setError(data.error);
        setLoading(false);
        setProgress(0);
        setProgressMessage('');
        localStorage.removeItem('extract_task_id');
        ws.close();
      } else if (data.type === 'cancelled') {
        setLoading(false);
        setProgress(0);
        setProgressMessage('Обработка отменена');
        localStorage.removeItem('extract_task_id');
        ws.close();
      }
    };

    ws.onerror = (err) => {
      console.error('WebSocket error:', err);
      setError('Ошибка соединения');
      setLoading(false);
    };

    ws.onclose = () => {
      console.log('WebSocket closed for extract task:', id);
    };

    wsRef.current = ws;
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      // Проверка типа файла на клиенте
      const allowedExtensions = ['.txt', '.pdf', '.docx', '.doc', '.rtf'];
      const fileExt = '.' + selectedFile.name.split('.').pop().toLowerCase();
      
      if (!allowedExtensions.includes(fileExt)) {
        setError(`Неподдерживаемый формат файла. Поддерживаются: TXT, PDF, DOCX, DOC, RTF`);
        setFile(null);
        return;
      }
      
      // Проверка размера файла (макс 10MB)
      const maxSize = 10 * 1024 * 1024; // 10MB
      if (selectedFile.size > maxSize) {
        setError(`Файл слишком большой. Максимальный размер: 10MB`);
        setFile(null);
        return;
      }
      
      setFile(selectedFile);
      setError(null);
      setResult('');
    }
  };

  const handleProcess = async () => {
    if (!file) {
      setError('Выберите файл для обработки');
      return;
    }

    setLoading(true);
    setError(null);
    setResult('');
    setProgress(0);
    setProgressMessage('Загружаем файл...');

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('extract_type', extractType);

      const response = await axios.post(`${API_BASE_URL}/api/v1/extract/start`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      const { task_id } = response.data;
      setTaskId(task_id);

      // Сохраняем task_id для восстановления
      localStorage.setItem('extract_task_id', task_id);

      // Подключаем WebSocket
      connectWebSocket(task_id);

    } catch (err) {
      console.error('Error starting extract:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка при обработке файла';
      setError(errorMsg);
      setLoading(false);
      setProgress(0);
    }
  };

  const handleCancel = () => {
    if (wsRef.current && taskId) {
      wsRef.current.send(JSON.stringify({ action: 'cancel' }));
    }
  };

  const handleCopyResult = () => {
    if (result) {
      navigator.clipboard.writeText(result);
    }
  };

  const handleReset = () => {
    setFile(null);
    setResult('');
    setError(null);
    setProgress(0);
    setProgressMessage('');
    setTaskId(null);
    localStorage.removeItem('extract_task_id');

    // Reset file input
    const fileInput = document.getElementById('extract-file-input');
    if (fileInput) fileInput.value = '';

    // Закрываем WebSocket
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  return (
    <div className="extract-container">
      <header className="extract-header">
        <h2>Выжимка</h2>
        <p className="extract-subtitle">
          Создайте краткую структурированную выжимку из документов. 
          Поддержка форматов: TXT, PDF, DOCX, DOC, RTF.
          Искусственный интеллект выделит ключевые моменты и тезисы.
        </p>
      </header>

      <main className="extract-content">
        {error && (
          <div className="extract-error-message">
            {error}
          </div>
        )}

        <section className="extract-input-section">
          <div className="extract-type-selector">
            <label htmlFor="extract-type-select">Выберите тематику</label>
            <select
              id="extract-type-select"
              className="extract-type-dropdown"
              value={extractType}
              onChange={(e) => setExtractType(e.target.value)}
              disabled={loading}
            >
              <option value="expert">👤 Эксперт</option>
              <option value="video">🎬 Видео</option>
              <option value="podcast">🎙️ Подкаст</option>
              <option value="interview">💬 Интервью</option>
              <option value="webinar">📺 Вебинар</option>
              <option value="general">📄 Общая тема</option>
            </select>
          </div>

          <div className="extract-file-upload">
            <label htmlFor="extract-file-input">Загрузите файл</label>
            <div className="extract-file-hint">
              Поддерживаемые форматы: TXT, PDF, DOCX, DOC, RTF (макс. 10MB)
            </div>
            <input
              id="extract-file-input"
              type="file"
              accept=".txt,.pdf,.docx,.doc,.rtf"
              onChange={handleFileChange}
              disabled={loading}
            />
            {file && (
              <div className="extract-file-info">
                <span>📄 {file.name}</span>
                <span className="extract-file-size">
                  ({(file.size / 1024).toFixed(1)} KB)
                </span>
              </div>
            )}
          </div>

          {loading && (
            <div className="extract-progress-section">
              <div className="extract-progress-bar-container">
                <div
                  className="extract-progress-bar"
                  style={{ width: `${progress}%` }}
                />
                <span className="extract-progress-text">{progress}%</span>
              </div>
              {progressMessage && (
                <div className="extract-progress-message">
                  {progressMessage}
                </div>
              )}
              <button
                className="extract-cancel-button"
                onClick={handleCancel}
              >
                Отменить
              </button>
            </div>
          )}

          {!loading && !result && (
            <button
              className="extract-process-button"
              onClick={handleProcess}
              disabled={loading || !file}
            >
              Создать выжимку
            </button>
          )}
        </section>

        {result && (
          <section className="extract-result-section">
            <div className="extract-result-header">
              <h3>
                <span style={{ color: '#32d74b' }}>✓</span> Результат
              </h3>
              <div className="extract-result-actions">
                <button
                  className="extract-copy-button"
                  onClick={handleCopyResult}
                  title="Копировать в буфер обмена"
                >
                  <span>Скопировать</span>
                </button>
                <button
                  className="extract-reset-button"
                  onClick={handleReset}
                  title="Обработать новый файл"
                >
                  <span>Новый файл</span>
                </button>
              </div>
            </div>

            <div className="extract-result-text">
              <pre>{result}</pre>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

export default Extract;
