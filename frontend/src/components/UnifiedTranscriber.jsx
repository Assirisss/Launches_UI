import React, { useState, useRef, useEffect, useCallback } from 'react';
import axios from 'axios';
import TranscriptionProgress from './TranscriptionProgress';
import './UnifiedTranscriber.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';
const WS_BASE_URL = import.meta.env.VITE_WS_URL || `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;

const UnifiedTranscriber = () => {
  // State
  const [file, setFile] = useState(null);
  const [taskId, setTaskId] = useState(null);
  const [ws, setWs] = useState(null);
  const [transcription, setTranscription] = useState('');
  const [transcriptionTitle, setTranscriptionTitle] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState([]);
  const [progress, setProgress] = useState({
    stage: null,
    stageNumber: 0,
    stageName: '',
    percent: 0,
    currentChunk: null,
    totalChunks: null,
    message: ''
  });

  // Saved transcriptions
  const [savedTranscriptions, setSavedTranscriptions] = useState([]);
  const [loadingTranscriptions, setLoadingTranscriptions] = useState(false);
  const [showViewDialog, setShowViewDialog] = useState(false);
  const [viewingTranscription, setViewingTranscription] = useState(null);
  const [showConfirmDialog, setShowConfirmDialog] = useState(false);
  const [confirmCallback, setConfirmCallback] = useState(null);
  const [confirmMessage, setConfirmMessage] = useState('');

  const fileInputRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const textareaRef = useRef(null);

  // Добавить лог
  const addLog = (message, type = 'info') => {
    const timestamp = new Date().toLocaleTimeString('ru-RU');
    setLogs(prev => [...prev, { timestamp, message, type }]);
  };

  // WebSocket connection
  const connectWebSocket = (taskId) => {
    // Очищаем предыдущий таймаут переподключения
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }

    const wsUrl = `${WS_BASE_URL}/api/v1/transcription/ws/${taskId}`;
    console.log('[WS] Connecting to:', wsUrl);
    addLog(`Подключение к WebSocket: ${wsUrl}`, 'info');

    const websocket = new WebSocket(wsUrl);

    websocket.onopen = () => {
      console.log('[WS] Connection opened');
      addLog('WebSocket подключен', 'success');
      reconnectAttemptsRef.current = 0;
    };

    websocket.onmessage = (event) => {
      console.log('[WS] Message received:', event.data);
      try {
        const data = JSON.parse(event.data);
        console.log('[WS] Parsed data:', data);

        if (data.type === 'completed') {
          // Транскрибация завершена
          setTranscription(data.result.text);
          setProgress({
            stage: 'completed',
            stageNumber: 4,
            stageName: 'Завершено',
            percent: 100,
            message: 'Транскрибация завершена успешно'
          });
          setLoading(false);
          addLog(`Транскрибация завершена (${data.result.text.length} символов)`, 'success');

          // Автосохранение с названием (из sessionStorage или имя файла)
          if (file) {
            const savedTitle = sessionStorage.getItem('transcription_title');
            const titleToUse = savedTitle || file.name;
            saveTranscription(
              data.result.text, 
              data.result.filename || file.name, 
              data.result.file_size || file.size,
              titleToUse
            );
          }

          // Очищаем sessionStorage
          sessionStorage.removeItem('transcription_task_id');
          sessionStorage.removeItem('transcription_progress');
          sessionStorage.removeItem('transcription_title');
        } else if (data.type === 'error') {
          // Ошибка транскрибации
          setError(data.error);
          setLoading(false);
          addLog(`Ошибка: ${data.error}`, 'error');

          // Очищаем sessionStorage
          sessionStorage.removeItem('transcription_task_id');
          sessionStorage.removeItem('transcription_progress');
          sessionStorage.removeItem('transcription_title');
        } else if (data.type === 'progress') {
          // Обновление прогресса
          const newProgress = {
            stage: data.stage,
            stageNumber: data.stage_number,
            stageName: data.stage_name,
            percent: data.progress_percent,
            currentChunk: data.current_chunk,
            totalChunks: data.total_chunks,
            message: data.message
          };
          setProgress(newProgress);
          
          // Сохраняем прогресс в sessionStorage
          if (taskId && loading) {
            sessionStorage.setItem('transcription_progress', JSON.stringify(newProgress));
          }

          addLog(data.message, 'info');
        }
      } catch (e) {
        console.error('Error parsing WebSocket message:', e);
      }
    };

    websocket.onerror = (error) => {
      console.error('WebSocket error:', error);
      addLog('Ошибка подключения WebSocket', 'error');
    };

    websocket.onclose = (event) => {
      console.log('[WS] Connection closed:', event.code, event.reason);
      addLog('WebSocket отключен', 'info');

      // Если задача не найдена (код 1008), очищаем sessionStorage и сбрасываем состояние
      if (event.code === 1008) {
        console.log('[WS] Task not found, clearing state');
        addLog('Задача не найдена на сервере. Возможно, сервер был перезапущен.', 'error');
        sessionStorage.removeItem('transcription_task_id');
        setLoading(false);
        setTaskId(null);
        setError('Задача не найдена. Попробуйте загрузить файл заново.');
        return;
      }

      // Автоматическое переподключение если задача еще выполняется
      if (loading && reconnectAttemptsRef.current < 5) {
        reconnectAttemptsRef.current += 1;
        const delay = Math.min(1000 * reconnectAttemptsRef.current, 5000);

        addLog(`Переподключение через ${delay/1000}с (попытка ${reconnectAttemptsRef.current}/5)`, 'info');

        reconnectTimeoutRef.current = setTimeout(() => {
          connectWebSocket(taskId);
        }, delay);
      } else if (reconnectAttemptsRef.current >= 5) {
        setError('Не удалось восстановить подключение. Обновите страницу.');
        setLoading(false);
      }
    };

    setWs(websocket);
  };

  // Восстановление состояния при загрузке
  useEffect(() => {
    const restoreState = async () => {
      // Восстанавливаем название из sessionStorage если есть
      const savedTitle = sessionStorage.getItem('transcription_title');
      if (savedTitle) {
        setTranscriptionTitle(savedTitle);
      }
      
      const savedTaskId = sessionStorage.getItem('transcription_task_id');
      if (savedTaskId) {
        setTaskId(savedTaskId);
        setLoading(true);
        addLog('Восстановление соединения с задачей...', 'info');
        
        // Восстанавливаем прогресс из sessionStorage сразу
        const savedProgress = sessionStorage.getItem('transcription_progress');
        if (savedProgress) {
          try {
            const progressData = JSON.parse(savedProgress);
            setProgress({
              stage: progressData.stage,
              stageNumber: progressData.stageNumber || 0,
              stageName: progressData.stageName || '',
              percent: progressData.percent || 0,
              currentChunk: progressData.currentChunk || null,
              totalChunks: progressData.totalChunks || null,
              message: progressData.message || 'Восстановление состояния...'
            });
            addLog(`Восстановлен этап: ${progressData.stageName} (${progressData.percent}%)`, 'info');
          } catch (e) {
            console.error('Error restoring progress from storage:', e);
          }
        }
        
        // Запрашиваем актуальный статус с сервера
        try {
          const statusResponse = await axios.get(
            `${API_BASE_URL}/api/v1/transcription/status/${savedTaskId}`
          );
          const status = statusResponse.data;
          
          // Обновляем прогресс актуальными данными с сервера
          setProgress({
            stage: status.stage,
            stageNumber: status.stage_number,
            stageName: status.stage_name,
            percent: status.progress_percent,
            currentChunk: status.current_chunk || null,
            totalChunks: status.total_chunks || null,
            message: `Текущий этап: ${status.stage_name} (${status.progress_percent}%)`
          });
          addLog(`Текущий статус: ${status.stage_name} (${status.progress_percent}%)`, 'success');
          
          // Если задача завершена или ошибка
          if (status.result) {
            setTranscription(status.result.result?.text || '');
            setLoading(false);
            addLog('Транскрибация уже завершена', 'success');
            sessionStorage.removeItem('transcription_task_id');
            sessionStorage.removeItem('transcription_progress');
            sessionStorage.removeItem('transcription_title');
            return;
          }
          
          if (status.error) {
            setError(status.error);
            setLoading(false);
            addLog(`Ошибка: ${status.error}`, 'error');
            sessionStorage.removeItem('transcription_task_id');
            sessionStorage.removeItem('transcription_progress');
            sessionStorage.removeItem('transcription_title');
            return;
          }
        } catch (err) {
          console.error('Error fetching task status:', err);
          // Если задача не найдена на сервере, продолжаем попытку подключения
          if (err.response?.status === 404) {
            addLog('Задача не найдена на сервере. Попытка подключения...', 'warning');
          }
        }
        
        // Подключаемся к WebSocket для получения обновлений
        connectWebSocket(savedTaskId);
      }
    };
    
    restoreState();

    // Cleanup при размонтировании
    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (ws) {
        ws.close();
      }
    };
  }, []);

  // Сохранение task_id и прогресса в sessionStorage
  useEffect(() => {
    if (taskId && loading) {
      sessionStorage.setItem('transcription_task_id', taskId);
      
      // Сохраняем текущий прогресс
      const progressToSave = {
        stage: progress.stage,
        stageNumber: progress.stageNumber,
        stageName: progress.stageName,
        percent: progress.percent,
        currentChunk: progress.currentChunk,
        totalChunks: progress.totalChunks,
        message: progress.message
      };
      sessionStorage.setItem('transcription_progress', JSON.stringify(progressToSave));
    } else {
      sessionStorage.removeItem('transcription_task_id');
      sessionStorage.removeItem('transcription_progress');
    }
  }, [taskId, loading, progress]);

  // Загрузка файла
  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (!selectedFile) return;

    // Валидация типа файла
    const isAudio = /\.(mp3|wav|ogg|m4a|webm)$/i.test(selectedFile.name);
    const isVideo = /\.(mp4|webm|mov|avi|mkv|m4v|flv|wmv)$/i.test(selectedFile.name);

    if (!isAudio && !isVideo) {
      setError('Неподдерживаемый формат файла. Используйте аудио (MP3, WAV, OGG, M4A) или видео (MP4, WEBM, MOV, AVI, MKV).');
      return;
    }

    setFile(selectedFile);
    setError(null);
    setTranscription('');
    // Не сбрасываем название при выборе файла - пользователь может его ввести заранее
    setLogs([]);

    const fileSizeMB = selectedFile.size / 1024 / 1024;
    const fileType = isVideo ? 'Видео' : 'Аудио';
    addLog(`${fileType} файл выбран: ${selectedFile.name} (${fileSizeMB.toFixed(2)} MB)`, 'info');
  };

  // Начать транскрибацию
  const startTranscription = async () => {
    if (!file) {
      setError('Выберите файл');
      return;
    }

    // Сохраняем название (или имя файла если пусто)
    const finalTitle = transcriptionTitle.trim() || file.name;
    
    setLoading(true);
    setError(null);
    setTranscription('');
    // НЕ сбрасываем transcriptionTitle - сохраняем его для использования при сохранении
    setProgress({
      stage: null,
      stageNumber: 0,
      stageName: 'Подготовка...',
      percent: 0,
      currentChunk: null,
      totalChunks: null,
      message: 'Загрузка файла на сервер...'
    });
    setLogs([]);
    
    // Сохраняем название в sessionStorage для использования при автосохранении
    sessionStorage.setItem('transcription_title', finalTitle);

    try {
      const formData = new FormData();
      formData.append('file', file);

      addLog('Отправка файла на сервер...', 'info');

      // Рассчитываем timeout в зависимости от размера файла
      // Минимум 5 минут, +1 минута на каждые 50MB
      const fileSizeMB = file.size / (1024 * 1024);
      const baseTimeout = 300000; // 5 минут базовый
      const additionalTimeout = Math.ceil(fileSizeMB / 50) * 60000; // +1 минута на каждые 50MB
      const totalTimeout = baseTimeout + additionalTimeout;

      addLog(`Размер файла: ${fileSizeMB.toFixed(2)} MB (timeout: ${(totalTimeout/60000).toFixed(1)} минут)`, 'info');

      const response = await axios.post(
        `${API_BASE_URL}/api/v1/transcription/start`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data'
          },
          timeout: totalTimeout,
          // Показываем прогресс загрузки
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total) {
              const percentCompleted = Math.round((progressEvent.loaded * 100) / progressEvent.total);
              setProgress(prev => ({
                ...prev,
                message: `Загрузка файла на сервер: ${percentCompleted}%`
              }));
            }
          }
        }
      );

      const { task_id, websocket_url } = response.data;
      setTaskId(task_id);

      addLog(`Задача создана: ${task_id}`, 'success');
      addLog('Подключение к WebSocket для отслеживания прогресса...', 'info');

      // Подключаемся к WebSocket
      connectWebSocket(task_id);
    } catch (err) {
      const errorMessage = err.response?.data?.detail || err.message || 'Ошибка при запуске транскрибации';
      setError(errorMessage);
      setLoading(false);
      addLog(`Ошибка: ${errorMessage}`, 'error');
    }
  };

  // Отменить транскрибацию
  const cancelTranscription = () => {
    addLog('Отмена транскрибации...', 'info');

    // Попробуем отправить команду отмены через WebSocket
    if (ws && ws.readyState === WebSocket.OPEN) {
      try {
        ws.send(JSON.stringify({ action: 'cancel' }));
      } catch (e) {
        console.error('Error sending cancel command:', e);
      }
    }

    // В любом случае сбрасываем состояние
    if (ws) {
      ws.close();
      setWs(null);
    }

    setLoading(false);
    setTaskId(null);
    setError('Транскрибация отменена');
    sessionStorage.removeItem('transcription_task_id');
    sessionStorage.removeItem('transcription_progress');
    sessionStorage.removeItem('transcription_title');

    // Очищаем таймаут переподключения
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    reconnectAttemptsRef.current = 0;
  };

  // Сбросить форму
  const resetForm = () => {
    setFile(null);
    setTaskId(null);
    setTranscription('');
    setTranscriptionTitle('');
    setError(null);
    sessionStorage.removeItem('transcription_title');
    setProgress({
      stage: null,
      stageNumber: 0,
      stageName: '',
      percent: 0,
      currentChunk: null,
      totalChunks: null,
      message: ''
    });
    setLogs([]);
    setLoading(false);

    if (ws) {
      ws.close();
      setWs(null);
    }

    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }

    sessionStorage.removeItem('transcription_task_id');
    sessionStorage.removeItem('transcription_progress');
  };

  // Скачать транскрипцию
  const downloadTranscription = () => {
    if (!transcription) return;

    const blob = new Blob([transcription], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `transcription_${file?.name?.replace(/\.[^/.]+$/, '') || 'file'}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);

    addLog('Транскрипция скачана', 'success');
  };

  // Копировать транскрипцию
  const copyTranscription = async () => {
    if (!transcription) return;

    try {
      await navigator.clipboard.writeText(transcription);
      addLog('Транскрипция скопирована в буфер обмена', 'success');
    } catch (err) {
      addLog('Ошибка при копировании', 'error');
    }
  };

  // Загрузка сохраненных транскрибаций
  const loadTranscriptions = useCallback(async () => {
    setLoadingTranscriptions(true);
    try {
      console.log('[loadTranscriptions] Loading transcriptions from:', `${API_BASE_URL}/api/v1/transcriptions?limit=100`);
      const response = await axios.get(`${API_BASE_URL}/api/v1/transcriptions?limit=100`);
      console.log('[loadTranscriptions] Response:', response.data);
      const transcriptions = response.data.transcriptions || response.data?.transcriptions || [];
      console.log('[loadTranscriptions] Found transcriptions:', transcriptions.length);
      setSavedTranscriptions(transcriptions);
      if (transcriptions.length > 0) {
        addLog(`Загружено транскрибаций: ${transcriptions.length}`, 'success');
      }
    } catch (err) {
      console.error('Error loading transcriptions:', err);
      console.error('Error details:', {
        message: err.message,
        response: err.response?.data,
        status: err.response?.status,
        url: err.config?.url
      });
      addLog(`Ошибка при загрузке сохраненных транскрибаций: ${err.message}`, 'error');
    } finally {
      setLoadingTranscriptions(false);
    }
  }, []);

  // Сохранение транскрибации в базу
  const saveTranscription = async (text, filename, fileSize, title = null) => {
    try {
      console.log('[saveTranscription] Saving transcription:', { filename, fileSize, textLength: text.length, title });
      const payload = {
        text: text,
        filename: filename,
        file_size: fileSize,
      };
      
      // Добавляем title только если он указан
      if (title && title.trim()) {
        payload.title = title.trim();
      }
      
      const response = await axios.post(`${API_BASE_URL}/api/v1/transcriptions/save`, payload);
      console.log('[saveTranscription] Save response:', response.data);
      addLog('Транскрибация сохранена в базу', 'success');
      // Обновляем список транскрибаций
      await loadTranscriptions();
    } catch (err) {
      console.error('Error saving transcription:', err);
      console.error('Error details:', {
        message: err.message,
        response: err.response?.data,
        status: err.response?.status,
        url: err.config?.url
      });
      addLog(`Ошибка при сохранении транскрибации в базу: ${err.message}`, 'error');
    }
  };

  // Удаление транскрибации
  const deleteTranscription = async (transcriptionId) => {
    const confirmed = await showConfirm('Вы уверены, что хотите удалить эту транскрибацию?');
    if (!confirmed) {
      return;
    }

    try {
      await axios.delete(`${API_BASE_URL}/api/v1/transcriptions/${transcriptionId}`);
      addLog('Транскрибация удалена', 'success');
      await loadTranscriptions();
    } catch (err) {
      console.error('Error deleting transcription:', err);
      addLog('Ошибка при удалении транскрибации', 'error');
    }
  };

  // Показать диалог подтверждения
  const showConfirm = (message) => {
    return new Promise((resolve) => {
      setConfirmMessage(message);
      setConfirmCallback(() => resolve);
      setShowConfirmDialog(true);
    });
  };

  // Обработка подтверждения
  const handleConfirm = (confirmed) => {
    if (confirmCallback) {
      confirmCallback(confirmed);
    }
    setShowConfirmDialog(false);
    setConfirmCallback(null);
  };

  // Загрузка транскрибаций при монтировании
  useEffect(() => {
    console.log('[UnifiedTranscriber] Component mounted, loading transcriptions...');
    loadTranscriptions();
  }, [loadTranscriptions]);

  // Блокировка прокрутки при открытом модальном окне
  useEffect(() => {
    if (showViewDialog) {
      document.body.style.overflow = 'hidden';
      if (textareaRef.current) {
        setTimeout(() => {
          textareaRef.current?.scrollTo(0, 0);
        }, 100);
      }
    } else {
      document.body.style.overflow = '';
    }
    return () => {
      document.body.style.overflow = '';
    };
  }, [showViewDialog]);

  return (
    <div className="unified-transcriber">
      <div className="unified-transcriber-header">
        <h2>Транскрибация</h2>
        <p className="unified-transcriber-subtitle">
          Преобразуйте аудио и видео в текст с высокой точностью. 
          Поддерживаются форматы: MP3, WAV, OGG, M4A, MP4, WEBM, MOV, AVI, MKV.
        </p>
      </div>

      {/* Зона загрузки файла */}
      <div
        className={`upload-zone ${file ? 'has-file' : ''} ${loading ? 'disabled' : ''}`}
        onClick={() => !loading && fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="audio/*,video/*"
          onChange={handleFileChange}
          disabled={loading}
          style={{ display: 'none' }}
        />

        {file ? (
          <div className="file-info">
            <span className="file-icon">
              {/\.(mp4|webm|mov|avi|mkv)$/i.test(file.name) ? '🎬' : '🎵'}
            </span>
            <div className="file-details">
              <span className="file-name">{file.name}</span>
              <span className="file-size">
                {(file.size / 1024 / 1024).toFixed(2)} MB
              </span>
            </div>
            <button
              className="remove-file"
              onClick={(e) => {
                e.stopPropagation();
                if (loading) {
                  // Если идет загрузка, отменяем транскрибацию
                  cancelTranscription();
                } else {
                  // Иначе просто сбрасываем форму
                  resetForm();
                }
              }}
              title={loading ? "Отменить транскрибацию" : "Удалить файл"}
            >
              ✕
            </button>
          </div>
        ) : (
          <div className="upload-placeholder">
            <span className="upload-icon">📁</span>
            <p>Перетащите файл сюда или нажмите для выбора</p>
            <span className="upload-hint">
              Максимальный размер файла не ограничен
            </span>
          </div>
        )}
      </div>

      {/* Поле для названия транскрибации */}
      {file && !loading && (
        <div className="transcription-title-section-before">
          <label htmlFor="transcription-title-before" className="transcription-title-label">
            Название транскрибации (необязательно)
          </label>
          <input
            id="transcription-title-before"
            type="text"
            className="transcription-title-input"
            placeholder={`По умолчанию: ${file.name}`}
            value={transcriptionTitle}
            onChange={(e) => setTranscriptionTitle(e.target.value)}
            maxLength={200}
          />
        </div>
      )}

      {/* Прогресс */}
      {loading && (
        <TranscriptionProgress
          progress={progress}
          onCancel={cancelTranscription}
        />
      )}

      {/* Кнопки управления */}
      <div className="controls">
        <button
          className="btn-primary"
          onClick={startTranscription}
          disabled={!file || loading}
        >
          {loading ? '⏳ Транскрибирую...' : '🎤 Начать транскрибацию'}
        </button>

        {transcription && (
          <>
            <button className="btn-secondary" onClick={downloadTranscription}>
              📥 Скачать
            </button>
            <button className="btn-secondary" onClick={copyTranscription}>
              📋 Копировать
            </button>
            <button className="btn-secondary" onClick={resetForm}>
              🔄 Новый файл
            </button>
          </>
        )}
      </div>

      {/* Ошибка */}
      {error && (
        <div className="error-message" style={{ whiteSpace: 'pre-line' }}>
          ⚠️ {error}
        </div>
      )}

      {/* Результат транскрибации */}
      {transcription && (
        <div className="transcription-result">
          <h4>Результат транскрибации</h4>
          <textarea
            className="transcription-text"
            value={transcription}
            readOnly
            rows={10}
          />
        </div>
      )}

      {/* Логи */}
      {logs.length > 0 && (
        <div className="logs-section">
          <h4>Лог операций</h4>
          <div className="logs-container">
            {logs.map((log, index) => (
              <div key={index} className={`log-entry log-${log.type}`}>
                <span className="log-time">[{log.timestamp}]</span>
                <span className="log-message">{log.message}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Сохраненные транскрибации */}
      <div className="saved-transcriptions">
        <div className="saved-transcriptions-header">
          <h3>История транскрибаций</h3>
          <button
            className="btn-refresh"
            onClick={loadTranscriptions}
            disabled={loadingTranscriptions}
            title="Обновить список"
          >
            🔄
          </button>
        </div>

        {loadingTranscriptions ? (
          <div className="loading-transcriptions">Загрузка...</div>
        ) : savedTranscriptions.length === 0 ? (
          <div className="no-transcriptions">Нет сохраненных транскрибаций</div>
        ) : (
          <div className="transcriptions-list">
            {savedTranscriptions.map((item) => (
              <div key={item.id} className="transcription-item">
                <div className="transcription-item-header">
                  <div className="transcription-item-info">
                    {item.title ? (
                      <span className="transcription-title-display">{item.title}</span>
                    ) : null}
                    <span className="transcription-filename">{item.filename}</span>
                    <span className="transcription-meta">
                      {(item.file_size / 1024 / 1024).toFixed(2)} MB • {item.text_length} символов
                    </span>
                    {item.created_at && (
                      <span className="transcription-date">
                        {new Date(item.created_at).toLocaleString('ru-RU')}
                      </span>
                    )}
                  </div>
                  <div className="transcription-item-actions">
                    <button
                      className="btn-view"
                      onClick={() => {
                        setViewingTranscription({
                          text: item.text,
                          filename: item.filename,
                          file_size: item.file_size,
                          created_at: item.created_at,
                          text_length: item.text_length,
                          title: item.title || null
                        });
                        setShowViewDialog(true);
                      }}
                      title="Просмотреть"
                    >
                      👁️
                    </button>
                    <button
                      className="btn-copy-item"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(item.text);
                          addLog('Транскрибация скопирована', 'success');
                        } catch (err) {
                          addLog('Ошибка при копировании', 'error');
                        }
                      }}
                      title="Копировать"
                    >
                      📋
                    </button>
                    <button
                      className="btn-delete"
                      onClick={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        deleteTranscription(item.id);
                      }}
                      title="Удалить"
                      type="button"
                    >
                      🗑️
                    </button>
                  </div>
                </div>
                <div className="transcription-item-preview">
                  {item.text.substring(0, 200)}
                  {item.text.length > 200 && '...'}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Модальное окно подтверждения */}
      {showConfirmDialog && (
        <div className="confirm-modal-overlay" onClick={() => handleConfirm(false)}>
          <div className="confirm-modal" onClick={(e) => e.stopPropagation()}>
            <div className="confirm-modal-content">
              <h3>Подтверждение</h3>
              <p>{confirmMessage}</p>
              <div className="confirm-modal-actions">
                <button
                  className="btn-secondary"
                  onClick={() => handleConfirm(false)}
                  style={{ marginRight: '10px' }}
                >
                  Отмена
                </button>
                <button
                  className="btn-primary"
                  onClick={() => handleConfirm(true)}
                  style={{ background: '#ff453a' }}
                >
                  Удалить
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Модальное окно просмотра транскрибации */}
      {showViewDialog && viewingTranscription && (
        <div className="confirm-modal-overlay" onClick={() => setShowViewDialog(false)}>
          <div className="view-transcription-modal" onClick={(e) => e.stopPropagation()}>
            <div className="view-transcription-header">
              <h3>
                {viewingTranscription.title ? (
                  <>{viewingTranscription.title}</>
                ) : (
                  <>{viewingTranscription.filename}</>
                )}
              </h3>
              <button
                className="close-view-modal"
                onClick={() => setShowViewDialog(false)}
                title="Закрыть"
              >
                ✕
              </button>
            </div>
            <div className="view-transcription-meta">
              {viewingTranscription.title && (
                <span className="view-transcription-filename">{viewingTranscription.filename}</span>
              )}
              <span>Размер: {(viewingTranscription.file_size / 1024 / 1024).toFixed(2)} MB</span>
              <span>Символов: {viewingTranscription.text_length}</span>
              {viewingTranscription.created_at && (
                <span>Дата: {new Date(viewingTranscription.created_at).toLocaleString('ru-RU')}</span>
              )}
            </div>
            <div className="view-transcription-content">
              <textarea
                ref={textareaRef}
                className="view-transcription-text"
                value={viewingTranscription.text}
                readOnly
                style={{
                  minHeight: '400px',
                  maxHeight: '60vh'
                }}
              />
            </div>
            <div className="view-transcription-actions">
              <button
                className="btn-secondary"
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(viewingTranscription.text);
                    addLog('Транскрибация скопирована', 'success');
                  } catch (err) {
                    addLog('Ошибка при копировании', 'error');
                  }
                }}
              >
                📋 Копировать
              </button>
              <button
                className="btn-secondary"
                onClick={() => {
                  setTranscription(viewingTranscription.text);
                  setFile({
                    name: viewingTranscription.filename,
                    size: viewingTranscription.file_size
                  });
                  setShowViewDialog(false);
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
              >
                📝 Загрузить в редактор
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default UnifiedTranscriber;
