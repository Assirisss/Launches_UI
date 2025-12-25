import React, { useState, useRef, useEffect, useCallback } from 'react';
import axios from 'axios';
import './AudioTranscriber.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const MAX_FILE_SIZE_MB = 9;
const STORAGE_KEY = 'audioTranscriberState';

function AudioTranscriber() {
  const [file, setFile] = useState(null);
  const [transcription, setTranscription] = useState('');
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [progressText, setProgressText] = useState('');
  const [estimatedTime, setEstimatedTime] = useState(null);
  const [elapsedTime, setElapsedTime] = useState(0);
  const [startTime, setStartTime] = useState(null);
  const [chunksProgress, setChunksProgress] = useState({ current: 0, total: 0 });
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState([]);
  const [savedTranscriptions, setSavedTranscriptions] = useState([]);
  const [loadingTranscriptions, setLoadingTranscriptions] = useState(false);
  const [showConfirmDialog, setShowConfirmDialog] = useState(false);
  const [confirmCallback, setConfirmCallback] = useState(null);
  const [confirmMessage, setConfirmMessage] = useState('');
  const [dontShowAgain, setDontShowAgain] = useState(false);
  const [showViewDialog, setShowViewDialog] = useState(false);
  const [viewingTranscription, setViewingTranscription] = useState(null);
  const fileInputRef = useRef(null);
  const textareaRef = useRef(null);

  // Блокировка прокрутки body при открытом модальном окне
  useEffect(() => {
    if (showViewDialog) {
      document.body.style.overflow = 'hidden';
      // Прокручиваем textarea в начало при открытии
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

  const DONT_SHOW_WARNING_KEY = 'audioTranscriber_dontShowTabSwitchWarning';

  const addLog = (message, type = 'info') => {
    const timestamp = new Date().toLocaleTimeString('ru-RU');
    setLogs(prev => [...prev, { timestamp, message, type }]);
  };

  // Функция для расчета примерного времени транскрибации
  const calculateEstimatedTime = (fileSizeMB) => {
    // Примерная оценка: 1 МБ аудио ≈ 1 минута аудио (при среднем битрейте)
    // Время транскрибации обычно составляет 1.5-2x от длительности аудио
    // Используем коэффициент 2 для более консервативной оценки
    const estimatedMinutes = fileSizeMB * 2;
    return Math.ceil(estimatedMinutes); // Округляем вверх до целых минут
  };

  // Форматирование времени в читаемый вид
  const formatTime = (seconds) => {
    if (seconds < 60) {
      return `${seconds} сек`;
    }
    const minutes = Math.floor(seconds / 60);
    const secs = seconds % 60;
    if (secs === 0) {
      return `${minutes} мин`;
    }
    return `${minutes} мин ${secs} сек`;
  };

  // Функция для показа модального диалога подтверждения
  const showConfirm = useCallback((message, skipDontShowCheck = false) => {
    // Проверяем, не отключил ли пользователь предупреждения (только если не пропущена проверка)
    if (!skipDontShowCheck) {
      const dontShow = localStorage.getItem(DONT_SHOW_WARNING_KEY) === 'true';
      if (dontShow) {
        // Если предупреждения отключены, автоматически подтверждаем
        return Promise.resolve(true);
      }
    }

    return new Promise((resolve) => {
      setConfirmMessage(message);
      setConfirmCallback(() => resolve);
      setDontShowAgain(false);
      setShowConfirmDialog(true);
    });
  }, []);

  const handleConfirm = (confirmed) => {
    // Сохраняем настройку "Don't show this again"
    if (dontShowAgain) {
      localStorage.setItem(DONT_SHOW_WARNING_KEY, 'true');
    }

    setShowConfirmDialog(false);
    if (confirmCallback) {
      confirmCallback(confirmed);
      setConfirmCallback(null);
    }
    
    // Если пользователь отменил, пытаемся вернуть фокус на вкладку
    if (!confirmed) {
      setTimeout(() => {
        window.focus();
      }, 100);
    }
  };

  // Загрузка сохраненных транскрибаций
  const loadTranscriptions = async () => {
    setLoadingTranscriptions(true);
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/transcriptions?limit=100`);
      setSavedTranscriptions(response.data.transcriptions || []);
    } catch (err) {
      console.error('Error loading transcriptions:', err);
      addLog('Ошибка при загрузке сохраненных транскрибаций', 'error');
    } finally {
      setLoadingTranscriptions(false);
    }
  };

  // Функция для восстановления состояния из sessionStorage
  const restoreStateFromStorage = useCallback(() => {
    const savedState = sessionStorage.getItem(STORAGE_KEY);
    if (savedState) {
      try {
        const state = JSON.parse(savedState);
        console.log('Restoring state from storage:', state);
        if (state.loading && state.fileInfo) {
          // Восстанавливаем состояние загрузки только если оно еще не восстановлено
          if (!loading || !file || file.name !== state.fileInfo.name) {
            setLoading(true);
            setProgress(state.progress || 0);
            setProgressText(state.progressText || 'Транскрибация в процессе...');
            setFile({
              name: state.fileInfo.name,
              size: state.fileInfo.size,
            });
            setLogs(state.logs || []);
            if (state.estimatedTime) {
              setEstimatedTime(state.estimatedTime);
            } else if (state.fileInfo) {
              // Если estimatedTime не было сохранено, пересчитываем на основе размера файла
              const fileSizeMB = state.fileInfo.size / (1024 * 1024);
              const estimatedMinutes = calculateEstimatedTime(fileSizeMB);
              setEstimatedTime(estimatedMinutes * 60);
            }
            // Восстанавливаем startTime для таймера, если загрузка была активна
            if (state.loading) {
              const savedElapsedTime = state.elapsedTime || 0;
              setElapsedTime(savedElapsedTime);
              setStartTime(Date.now() - savedElapsedTime * 1000);
            }
            addLog('Восстановлено состояние транскрибации. Запрос продолжает выполняться в фоне.', 'info');
            return true;
          }
        } else if (state.fileInfo && !state.loading) {
          // Если файл был выбран, но транскрибация не идет - восстанавливаем только файл
          if (!file || file.name !== state.fileInfo.name) {
            setFile({
              name: state.fileInfo.name,
              size: state.fileInfo.size,
            });
            if (state.estimatedTime) {
              setEstimatedTime(state.estimatedTime);
            }
            if (state.transcription) {
              setTranscription(state.transcription);
            }
            setLogs(state.logs || []);
          }
        }
      } catch (e) {
        console.error('Error restoring state from storage:', e);
        sessionStorage.removeItem(STORAGE_KEY);
      }
    }
    return false;
  }, [loading, file]);

  // Загрузка транскрибаций при монтировании компонента
  useEffect(() => {
    loadTranscriptions();
    
    // Восстанавливаем состояние при монтировании
    restoreStateFromStorage();

    // Также восстанавливаем при событии pageshow (при возврате на вкладку или перезагрузке)
    const handlePageShow = (e) => {
      // Восстанавливаем состояние и при перезагрузке, и при возврате из кэша
      console.log('Page shown, restoring state');
      restoreStateFromStorage();
    };

    window.addEventListener('pageshow', handlePageShow);
    return () => {
      window.removeEventListener('pageshow', handlePageShow);
    };
  }, [restoreStateFromStorage]);

  // Функция для сохранения состояния
  const saveStateToStorage = useCallback(() => {
    if (loading || file) {
      const stateToSave = {
        loading,
        progress,
        progressText,
        fileInfo: file ? {
          name: file.name,
          size: file.size,
        } : null,
        transcription,
        logs: logs.slice(-10),
        estimatedTime,
        elapsedTime,
      };
      try {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stateToSave));
      } catch (e) {
        console.error('Error saving state to storage:', e);
      }
    }
  }, [loading, progress, progressText, file, transcription, logs, estimatedTime, elapsedTime]);

  // Сохранение и восстановление состояния при переключении вкладок
  useEffect(() => {
    const handleVisibilityChange = () => {
      if (document.hidden) {
        // Перед тем как вкладка станет скрытой - принудительно сохраняем состояние
        console.log('Tab hidden, saving state...');
        saveStateToStorage();
        
        // Дополнительное синхронное сохранение текущего состояния
        if (loading || file) {
          const stateToSave = {
            loading,
            progress,
            progressText,
            fileInfo: file ? {
              name: file.name,
              size: file.size,
            } : null,
            transcription,
            logs: logs.slice(-10),
            estimatedTime,
            elapsedTime,
          };
          try {
            sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stateToSave));
            console.log('State saved synchronously on tab hide');
          } catch (e) {
            console.error('Error saving state synchronously:', e);
          }
        }
      } else {
        // Когда вкладка становится видимой снова - восстанавливаем состояние
        console.log('Tab visible, restoring state...');
        restoreStateFromStorage();
      }
    };

    // Также сохраняем при потере фокуса окна
    const handleWindowBlur = () => {
      console.log('Window blur, saving state...');
      saveStateToStorage();
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    window.addEventListener('blur', handleWindowBlur);
    
    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      window.removeEventListener('blur', handleWindowBlur);
    };
  }, [loading, progress, progressText, file, transcription, logs, estimatedTime, saveStateToStorage, restoreStateFromStorage]);

  // Предупреждение при попытке покинуть страницу во время транскрибации
  useEffect(() => {
    const handleBeforeUnload = (e) => {
      if (loading) {
        // Современные браузеры игнорируют кастомное сообщение, но показывают стандартное предупреждение
        e.preventDefault();
        // Для совместимости со старыми браузерами
        e.returnValue = 'Идет транскрибация. Все несохраненные данные будут потеряны. Вы уверены, что хотите покинуть страницу?';
        return e.returnValue;
      }
    };

    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => {
      window.removeEventListener('beforeunload', handleBeforeUnload);
    };
  }, [loading]);


  // Сохранение состояния в sessionStorage (синхронно при каждом изменении)
  useEffect(() => {
    if (loading || file) {
      const stateToSave = {
        loading,
        progress,
        progressText,
        fileInfo: file ? {
          name: file.name,
          size: file.size,
        } : null,
        transcription,
        logs: logs.slice(-10), // Сохраняем последние 10 логов
        estimatedTime,
        elapsedTime,
      };
      try {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stateToSave));
        console.log('State saved to sessionStorage:', { loading, fileName: file?.name });
      } catch (e) {
        console.error('Error saving state to sessionStorage:', e);
      }
    } else {
      // Очищаем сохраненное состояние, если транскрибация завершена
      sessionStorage.removeItem(STORAGE_KEY);
    }
  }, [loading, progress, progressText, file, transcription, logs, estimatedTime, elapsedTime]);


  // Сохранение транскрибации
  const saveTranscription = async () => {
    if (!transcription || !file) {
      return;
    }

    try {
      await axios.post(`${API_BASE_URL}/api/v1/transcriptions/save`, {
        text: transcription,
        filename: file.name,
        file_size: file.size,
      });
      addLog('Транскрибация сохранена', 'success');
      // Обновляем список транскрибаций
      await loadTranscriptions();
    } catch (err) {
      console.error('Error saving transcription:', err);
      addLog('Ошибка при сохранении транскрибации', 'error');
    }
  };

  // Удаление транскрибации
  const deleteTranscription = async (transcriptionId) => {
    // Для удаления всегда показываем подтверждение, игнорируя настройку "Don't show this again"
    const confirmed = await showConfirm('Вы уверены, что хотите удалить эту транскрибацию?', true);
    if (!confirmed) {
      return;
    }

    try {
      await axios.delete(`${API_BASE_URL}/api/v1/transcriptions/${transcriptionId}`);
      addLog('Транскрибация удалена', 'success');
      // Обновляем список транскрибаций
      await loadTranscriptions();
    } catch (err) {
      console.error('Error deleting transcription:', err);
      addLog('Ошибка при удалении транскрибации', 'error');
    }
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      // Проверяем тип файла
      const allowedTypes = ['audio/mpeg', 'audio/mp3', 'audio/wav', 'audio/ogg', 'audio/m4a', 'audio/webm', 'video/mp4', 'video/webm'];
      if (!allowedTypes.includes(selectedFile.type) && !selectedFile.name.match(/\.(mp3|wav|ogg|m4a|webm|mp4)$/i)) {
        setError('Неподдерживаемый формат файла. Используйте MP3, WAV, OGG, M4A или MP4.');
        return;
      }

      // Нет ограничения на размер - сервер автоматически разобьет большие файлы
      const fileSizeMB = selectedFile.size / (1024 * 1024);

      setFile(selectedFile);
      setError(null);
      setTranscription('');
      setLogs([]);
      setProgress(0);
      setProgressText('');
      
      // Рассчитываем примерное время транскрибации
      const estimatedMinutes = calculateEstimatedTime(fileSizeMB);
      setEstimatedTime(estimatedMinutes * 60); // Конвертируем в секунды
      setElapsedTime(0);
      setStartTime(null);

      addLog(`Файл выбран: ${selectedFile.name} (${fileSizeMB.toFixed(2)} MB)`, 'info');
      addLog(`Примерное время транскрибации: ~${estimatedMinutes} мин`, 'info');
      console.log('File selected:', selectedFile.name, selectedFile.size);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const droppedFile = e.dataTransfer.files[0];
    if (droppedFile) {
      handleFileChange({ target: { files: [droppedFile] } });
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
  };

  const transcribe = async () => {
    if (!file) {
      setError('Выберите аудио файл');
      return;
    }

    // Нет ограничения на размер - сервер автоматически разобьет большие файлы
    const fileSizeMB = file.size / (1024 * 1024);

    setLoading(true);
    setError(null);
    setTranscription('');
    setProgress(0);
    setProgressText('Обработка файла...');
    setLogs([]);
    setElapsedTime(0);
    setStartTime(Date.now()); // Запускаем таймер

    addLog('Начало транскрибации...', 'info');
    addLog(`Файл: ${file.name} (${fileSizeMB.toFixed(2)} MB)`, 'info');
    if (estimatedTime) {
      addLog(`Примерное время: ~${formatTime(estimatedTime)}`, 'info');
    }

    try {
      setProgress(10);
      setProgressText('Отправка файла на сервер...');

      const formData = new FormData();
      formData.append('file', file);

      setProgress(30);
      setProgressText('Проверка размера файла...');
      setChunksProgress({ current: 0, total: 0 });

      const response = await axios.post(
        `${API_BASE_URL}/api/v1/transcribe`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
          timeout: 600000, // 10 минут таймаут для больших файлов
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total) {
              const uploadProgress = Math.round((progressEvent.loaded * 100) / progressEvent.total);
              const newProgress = 30 + Math.round(uploadProgress * 0.3); // 30-60% для загрузки
              setProgress(newProgress);
              setProgressText(`Загрузка файла: ${uploadProgress}%`);
            } else {
              // Если размер неизвестен, показываем общий прогресс
              setProgressText('Загрузка файла...');
            }
          },
        }
      );

      if (response.data && response.data.transcription) {
        setTranscription(response.data.transcription);
        setProgress(100);
        
        // Если файл был разбит на части, показываем информацию
        if (response.data.auto_split && response.data.chunks_count) {
          setChunksProgress({ 
            current: response.data.chunks_count, 
            total: response.data.chunks_count 
          });
          setProgressText(`Готово! Обработано ${response.data.chunks_count} из ${response.data.chunks_count} частей`);
          addLog(`Транскрибация завершена: ${response.data.chunks_count} частей по ${response.data.chunk_duration_minutes} минут (${response.data.transcription.length} символов)`, 'success');
        } else {
          setProgressText('Готово!');
          addLog(`Транскрибация завершена (${response.data.transcription.length} символов)`, 'success');
        }
        
        // Автоматически сохраняем транскрибацию
        try {
          await axios.post(`${API_BASE_URL}/api/v1/transcriptions/save`, {
            text: response.data.transcription,
            filename: file.name,
            file_size: file.size,
          });
          addLog('Транскрибация автоматически сохранена', 'success');
          // Обновляем список транскрибаций
          await loadTranscriptions();
        } catch (saveErr) {
          console.error('Error auto-saving transcription:', saveErr);
          // Не показываем ошибку пользователю, так как транскрибация успешна
        }
        
        // Очищаем сохраненное состояние после успешной транскрибации
        sessionStorage.removeItem(STORAGE_KEY);
      } else {
        throw new Error('Ответ от сервера не содержит транскрипции');
      }
    } catch (err) {
      console.error('Transcription error:', err);
      const errorMessage = err.response?.data?.detail || err.response?.data?.message || err.message || 'Ошибка при транскрибации';
      setError(`Ошибка: ${errorMessage}`);
      setProgress(0);
      setProgressText('');
      addLog(`Ошибка: ${errorMessage}`, 'error');
      
      // Очищаем сохраненное состояние при ошибке
      sessionStorage.removeItem(STORAGE_KEY);
    } finally {
      setLoading(false);
      setStartTime(null); // Останавливаем таймер
    }
  };

  // Таймер для отслеживания прошедшего времени
  useEffect(() => {
    if (!loading || !startTime) {
      return;
    }

    const interval = setInterval(() => {
      const elapsed = Math.floor((Date.now() - startTime) / 1000);
      setElapsedTime(elapsed);
    }, 1000);

    return () => clearInterval(interval);
  }, [loading, startTime]);

  const downloadTranscription = () => {
    if (!transcription) return;

    const blob = new Blob([transcription], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `transcription_${file?.name?.replace(/\.[^/.]+$/, '') || 'audio'}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    addLog('Транскрипция скачана', 'success');
  };

  const copyTranscription = async () => {
    if (!transcription) return;

    try {
      await navigator.clipboard.writeText(transcription);
      addLog('Транскрипция скопирована в буфер обмена', 'success');
    } catch (err) {
      addLog('Ошибка при копировании', 'error');
    }
  };

  const resetForm = () => {
    setFile(null);
    setTranscription('');
    setError(null);
    setProgress(0);
    setProgressText('');
    setLogs([]);
    setLoading(false);
    setEstimatedTime(null);
    setElapsedTime(0);
    setStartTime(null);
    setChunksProgress({ current: 0, total: 0 });
    // Очищаем сохраненное состояние
    sessionStorage.removeItem(STORAGE_KEY);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const cancelLoading = () => {
    // Полностью сбрасываем состояние, включая файл
    setFile(null);
    setTranscription('');
    setError(null);
    setProgress(0);
    setProgressText('');
    setLogs([]);
    setLoading(false);
    setEstimatedTime(null);
    setElapsedTime(0);
    setStartTime(null);
    setChunksProgress({ current: 0, total: 0 });
    // Очищаем сохраненное состояние
    sessionStorage.removeItem(STORAGE_KEY);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
    addLog('Загрузка отменена', 'info');
  };

  return (
    <div className="audio-transcriber">
      <h2>🎙️ Транскрибация аудио</h2>
      <p className="subtitle">Преобразуйте аудио в текст с помощью AI</p>

      {/* Зона загрузки файла */}
      <div 
        className={`upload-zone ${file ? 'has-file' : ''} ${loading ? 'disabled' : ''}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onClick={() => !loading && fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="audio/*,video/mp4,video/webm"
          onChange={handleFileChange}
          disabled={loading}
          style={{ display: 'none' }}
        />
        
        {file ? (
          <div className="file-info">
            <span className="file-icon">🎵</span>
            <div className="file-details">
              <span className="file-name">{file.name}</span>
              <div className="file-meta">
                <span className="file-size">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
                {estimatedTime && !loading && (
                  <span className="estimated-time-badge">
                    ⏱️ ~{formatTime(estimatedTime)}
                  </span>
                )}
              </div>
            </div>
            {!loading && (
              <button className="remove-file" onClick={(e) => { e.stopPropagation(); resetForm(); }}>
                ✕
              </button>
            )}
          </div>
        ) : (
          <div className="upload-placeholder">
            <span className="upload-icon">📁</span>
            <p>Перетащите аудио файл сюда или нажмите для выбора</p>
            <span className="upload-hint">Поддерживаются: MP3, WAV, OGG, M4A, MP4 (большие файлы автоматически разбиваются на части)</span>
          </div>
        )}
      </div>

      {/* Прогресс бар */}
      {loading && (
        <div className="progress-section">
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${progress}%` }}></div>
          </div>
          <div className="progress-info">
            <span className="progress-text">{progressText}</span>
            <span className="progress-percent">{progress}%</span>
          </div>
          {chunksProgress.total > 0 && (
            <div className="chunks-progress">
              <span className="chunks-progress-text">
                Части: {chunksProgress.current} / {chunksProgress.total}
              </span>
              <div className="chunks-progress-bar">
                <div 
                  className="chunks-progress-fill" 
                  style={{ width: `${(chunksProgress.current / chunksProgress.total) * 100}%` }}
                ></div>
              </div>
            </div>
          )}
          <div className="time-info">
            <span className="elapsed-time">Прошло: {formatTime(elapsedTime)}</span>
            {estimatedTime && (
              <span className="estimated-time">
                Примерно: ~{formatTime(estimatedTime)}
              </span>
            )}
          </div>
          <div className="progress-actions">
            <button 
              className="btn-cancel-loading"
              onClick={cancelLoading}
              title="Отменить загрузку"
            >
              ✕ Сбросить загрузку
            </button>
          </div>
        </div>
      )}

      {/* Кнопки управления */}
      <div className="controls">
        <button 
          className="btn-primary"
          onClick={transcribe}
          disabled={!file || loading}
        >
          {loading ? '⏳ Транскрибирую...' : '🎤 Транскрибировать'}
        </button>
        
        {transcription && (
          <>
            <button className="btn-secondary" onClick={downloadTranscription}>
              📥 Скачать
            </button>
            <button className="btn-secondary" onClick={copyTranscription}>
              📋 Копировать
            </button>
          </>
        )}
      </div>

      {/* Ошибка */}
      {error && (
        <div className="error-message">
          ⚠️ {error}
        </div>
      )}

      {/* Логи */}
      {logs.length > 0 && (
        <div className="logs-section">
          <h4>📋 Лог операций</h4>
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

      {/* Список сохраненных транскрибаций */}
      <div className="saved-transcriptions-section">
        <div className="transcriptions-header">
          <h3>📚 Сохраненные транскрибации</h3>
          <button 
            className="btn-refresh" 
            onClick={loadTranscriptions}
            disabled={loadingTranscriptions}
            title="Обновить список"
          >
            {loadingTranscriptions ? '⏳' : '🔄'}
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
                    <span className="transcription-filename">📄 {item.filename}</span>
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
                          text_length: item.text_length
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
            <div className="confirm-modal-icon">
              <svg width="64" height="64" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
                {/* Буква A */}
                <path d="M32 12 L20 52 L28 52 L30 44 L34 44 L36 52 L44 52 L32 12 Z" 
                      stroke="url(#gradient)" 
                      strokeWidth="3" 
                      strokeLinecap="round" 
                      strokeLinejoin="round" 
                      fill="none"/>
                {/* Горизонтальная линия в A */}
                <path d="M28 36 L36 36" 
                      stroke="url(#gradient)" 
                      strokeWidth="3" 
                      strokeLinecap="round"/>
                {/* Молния */}
                <path d="M38 20 L42 28 L38 28 L40 36 L46 24 L42 24 L38 20 Z" 
                      fill="url(#gradient)" 
                      stroke="url(#gradient)" 
                      strokeWidth="1.5" 
                      strokeLinecap="round" 
                      strokeLinejoin="round"/>
                <defs>
                  <linearGradient id="gradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#667eea" />
                    <stop offset="100%" stopColor="#764ba2" />
                  </linearGradient>
                </defs>
              </svg>
            </div>
            <div className="confirm-modal-title">
              Подтвердите действие на {window.location.hostname || 'localhost:3000'}
            </div>
            <div className="confirm-modal-message">
              {confirmMessage ? confirmMessage.split('\n\n').map((line, idx) => (
                <React.Fragment key={idx}>
                  {line}
                  {idx < confirmMessage.split('\n\n').length - 1 && <><br /><br /></>}
                </React.Fragment>
              )) : 'Вы уверены, что хотите продолжить?'}
            </div>
            <div className="confirm-modal-checkbox">
              <label>
                <input
                  type="checkbox"
                  checked={dontShowAgain}
                  onChange={(e) => setDontShowAgain(e.target.checked)}
                />
                <span>Don't show this again</span>
              </label>
            </div>
            <div className="confirm-modal-actions">
              <button 
                className="confirm-modal-btn cancel"
                onClick={() => handleConfirm(false)}
              >
                Cancel
              </button>
              <button 
                className="confirm-modal-btn confirm"
                onClick={() => handleConfirm(true)}
              >
                OK
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Модальное окно просмотра транскрибации */}
      {showViewDialog && viewingTranscription && (
        <div className="confirm-modal-overlay" onClick={() => setShowViewDialog(false)}>
          <div className="view-transcription-modal" onClick={(e) => e.stopPropagation()}>
            <div className="view-transcription-header">
              <h3>📄 {viewingTranscription.filename}</h3>
              <button 
                className="close-view-modal"
                onClick={() => setShowViewDialog(false)}
                title="Закрыть"
              >
                ✕
              </button>
            </div>
            <div className="view-transcription-meta">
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
              <button
                className="btn-primary"
                onClick={() => setShowViewDialog(false)}
              >
                Закрыть
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default AudioTranscriber;
