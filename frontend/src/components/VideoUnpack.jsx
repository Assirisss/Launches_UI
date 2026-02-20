import React, { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import TranscriptionProgress from './TranscriptionProgress';
import './VideoUnpack.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';
const WS_BASE_URL = import.meta.env.VITE_WS_URL || `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;

const FORMAT_OPTIONS = [
  { value: 'personality', label: '👤 Распаковка личности' },
  { value: 'video',       label: '🎬 Видео — главные идеи' },
  { value: 'general',     label: '🔍 Общая тематика' },
];

const HISTORY_KEY = 'video_unpack_history';
const MAX_HISTORY = 20;

function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]');
  } catch {
    return [];
  }
}

function saveToHistory(entry) {
  try {
    const history = loadHistory();
    const updated = [entry, ...history].slice(0, MAX_HISTORY);
    localStorage.setItem(HISTORY_KEY, JSON.stringify(updated));
  } catch {
    // ignore storage errors
  }
}

function deleteFromHistory(id) {
  try {
    const history = loadHistory().filter(h => h.id !== id);
    localStorage.setItem(HISTORY_KEY, JSON.stringify(history));
  } catch {
    // ignore
  }
}

const VideoUnpack = () => {
  const [file, setFile] = useState(null);
  const [format, setFormat] = useState('general');
  const [taskId, setTaskId] = useState(null);
  const [ws, setWs] = useState(null);
  const [extraction, setExtraction] = useState('');
  const [status, setStatus] = useState('idle'); // idle | transcribing | extracting | done | error
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState([]);
  const [progress, setProgress] = useState({
    stage: null,
    stageNumber: 0,
    stageName: '',
    percent: 0,
    currentChunk: null,
    totalChunks: null,
    message: '',
  });
  const [history, setHistory] = useState(loadHistory);
  const [viewingItem, setViewingItem] = useState(null);

  const fileInputRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const textareaRef = useRef(null);

  const loading = status === 'transcribing' || status === 'extracting';

  const addLog = (message, type = 'info') => {
    const timestamp = new Date().toLocaleTimeString('ru-RU');
    setLogs(prev => [...prev, { timestamp, message, type }]);
  };

  const connectWebSocket = (tid, filename, fmt) => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }

    const wsUrl = `${WS_BASE_URL}/api/v1/transcription/ws/${tid}`;
    addLog(`Подключение к WebSocket...`, 'info');
    const websocket = new WebSocket(wsUrl);

    websocket.onopen = () => {
      addLog('WebSocket подключен', 'success');
      reconnectAttemptsRef.current = 0;
    };

    websocket.onmessage = async (event) => {
      try {
        const data = JSON.parse(event.data);

        if (data.type === 'completed') {
          addLog(`Транскрипция завершена (${data.result.text.length} симв.)`, 'success');
          // Now call LLM extraction
          await runExtraction(data.result.text, filename || '', fmt);
        } else if (data.type === 'error') {
          setError(data.error);
          setStatus('error');
          addLog(`Ошибка: ${data.error}`, 'error');
          sessionStorage.removeItem('vunpack_task_id');
        } else if (data.type === 'progress') {
          const newProgress = {
            stage: data.stage,
            stageNumber: data.stage_number,
            stageName: data.stage_name,
            percent: data.progress_percent,
            currentChunk: data.current_chunk,
            totalChunks: data.total_chunks,
            message: data.message,
          };
          setProgress(newProgress);
          addLog(data.message, 'info');
        }
      } catch (e) {
        console.error('WS parse error:', e);
      }
    };

    websocket.onerror = () => {
      addLog('Ошибка подключения WebSocket', 'error');
    };

    websocket.onclose = (event) => {
      addLog('WebSocket отключен', 'info');

      if (event.code === 1008) {
        setStatus('error');
        setError('Задача не найдена. Попробуйте загрузить файл заново.');
        sessionStorage.removeItem('vunpack_task_id');
        return;
      }

      if (status === 'transcribing' && reconnectAttemptsRef.current < 5) {
        reconnectAttemptsRef.current += 1;
        const delay = Math.min(1000 * reconnectAttemptsRef.current, 5000);
        addLog(`Переподключение через ${delay / 1000}с (${reconnectAttemptsRef.current}/5)`, 'info');
        reconnectTimeoutRef.current = setTimeout(() => connectWebSocket(tid, filename, fmt), delay);
      } else if (reconnectAttemptsRef.current >= 5) {
        setError('Не удалось восстановить подключение. Обновите страницу.');
        setStatus('error');
      }
    };

    setWs(websocket);
  };

  const runExtraction = async (text, filename, fmt) => {
    setStatus('extracting');
    setProgress({
      stage: 'extracting',
      stageNumber: 5,
      stageName: 'Создаём выжимку...',
      percent: 95,
      message: 'LLM анализирует транскрипцию',
    });
    addLog('Отправляем транскрипцию в LLM...', 'info');

    try {
      const response = await axios.post(`${API_BASE_URL}/api/v1/video-unpack/extract`, {
        text,
        format: fmt,
        filename,
      });
      const result = response.data.extraction;
      setExtraction(result);
      setStatus('done');
      setProgress({
        stage: 'done',
        stageNumber: 5,
        stageName: 'Готово',
        percent: 100,
        message: 'Выжимка создана',
      });
      addLog('Выжимка готова!', 'success');
      sessionStorage.removeItem('vunpack_task_id');

      // Save to localStorage history
      const entry = {
        id: Date.now().toString(),
        filename,
        format: fmt,
        formatLabel: FORMAT_OPTIONS.find(o => o.value === fmt)?.label || fmt,
        extraction: result,
        date: new Date().toISOString(),
      };
      saveToHistory(entry);
      setHistory(loadHistory());
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Ошибка при создании выжимки';
      setError(msg);
      setStatus('error');
      addLog(`Ошибка выжимки: ${msg}`, 'error');
      sessionStorage.removeItem('vunpack_task_id');
    }
  };

  // Restore in-progress task on mount
  useEffect(() => {
    const savedTaskId = sessionStorage.getItem('vunpack_task_id');
    const savedFormat = sessionStorage.getItem('vunpack_format') || 'general';
    const savedFilename = sessionStorage.getItem('vunpack_filename') || '';
    if (savedTaskId) {
      setTaskId(savedTaskId);
      setFormat(savedFormat);
      setStatus('transcribing');
      addLog('Восстановление соединения...', 'info');
      connectWebSocket(savedTaskId, savedFilename, savedFormat);
    }
    return () => {
      if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
      if (ws) ws.close();
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Block scroll when modal open
  useEffect(() => {
    if (viewingItem) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = '';
    }
    return () => { document.body.style.overflow = ''; };
  }, [viewingItem]);

  const handleFileChange = (e) => {
    const selected = e.target.files[0];
    if (!selected) return;
    const isAudio = /\.(mp3|wav|ogg|m4a|webm)$/i.test(selected.name);
    const isVideo = /\.(mp4|webm|mov|avi|mkv|m4v|flv|wmv)$/i.test(selected.name);
    if (!isAudio && !isVideo) {
      setError('Неподдерживаемый формат. Используйте аудио (MP3, WAV, OGG, M4A) или видео (MP4, WEBM, MOV, AVI, MKV).');
      return;
    }
    setFile(selected);
    setError(null);
    setExtraction('');
    setStatus('idle');
    setLogs([]);
    addLog(`Файл выбран: ${selected.name} (${(selected.size / 1024 / 1024).toFixed(2)} MB)`, 'info');
  };

  const startUnpack = async () => {
    if (!file) { setError('Выберите файл'); return; }

    setStatus('transcribing');
    setError(null);
    setExtraction('');
    setProgress({ stage: null, stageNumber: 0, stageName: 'Подготовка...', percent: 0, message: 'Загрузка файла на сервер...' });
    setLogs([]);

    sessionStorage.setItem('vunpack_format', format);
    sessionStorage.setItem('vunpack_filename', file.name);

    try {
      const formData = new FormData();
      formData.append('file', file);

      const fileSizeMB = file.size / (1024 * 1024);
      const timeout = 300000 + Math.ceil(fileSizeMB / 50) * 60000;
      addLog('Отправка файла на сервер...', 'info');

      const response = await axios.post(
        `${API_BASE_URL}/api/v1/transcription/start`,
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          timeout,
          onUploadProgress: (e) => {
            if (e.total) {
              const pct = Math.round((e.loaded * 100) / e.total);
              setProgress(prev => ({ ...prev, message: `Загрузка: ${pct}%` }));
            }
          },
        }
      );

      const { task_id } = response.data;
      setTaskId(task_id);
      sessionStorage.setItem('vunpack_task_id', task_id);
      addLog(`Задача создана: ${task_id}`, 'success');

      connectWebSocket(task_id, file.name, format);
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || 'Ошибка при запуске';
      setError(msg);
      setStatus('error');
      addLog(`Ошибка: ${msg}`, 'error');
    }
  };

  const cancelProcess = () => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      try { ws.send(JSON.stringify({ action: 'cancel' })); } catch {}
    }
    if (ws) { ws.close(); setWs(null); }
    setStatus('idle');
    setTaskId(null);
    setError('Операция отменена');
    sessionStorage.removeItem('vunpack_task_id');
    sessionStorage.removeItem('vunpack_format');
    sessionStorage.removeItem('vunpack_filename');
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    reconnectAttemptsRef.current = 0;
  };

  const resetForm = () => {
    setFile(null);
    setTaskId(null);
    setExtraction('');
    setError(null);
    setStatus('idle');
    setProgress({ stage: null, stageNumber: 0, stageName: '', percent: 0, message: '' });
    setLogs([]);
    if (ws) { ws.close(); setWs(null); }
    if (fileInputRef.current) fileInputRef.current.value = '';
    sessionStorage.removeItem('vunpack_task_id');
    sessionStorage.removeItem('vunpack_format');
    sessionStorage.removeItem('vunpack_filename');
  };

  const copyExtraction = async () => {
    if (!extraction) return;
    try {
      await navigator.clipboard.writeText(extraction);
      addLog('Выжимка скопирована', 'success');
    } catch {
      addLog('Ошибка при копировании', 'error');
    }
  };

  const downloadExtraction = () => {
    if (!extraction) return;
    const blob = new Blob([extraction], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `unpack_${file?.name?.replace(/\.[^/.]+$/, '') || 'video'}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleDeleteHistory = (id) => {
    deleteFromHistory(id);
    setHistory(loadHistory());
  };

  return (
    <div className="video-unpack">
      <div className="video-unpack-header">
        <h2>Распаковка видео в контекст</h2>
        <p className="video-unpack-subtitle">
          Загрузите видео или аудио — получите структурированную выжимку с ключевыми идеями.
          Поддерживаются: MP3, WAV, M4A, MP4, MOV, AVI, MKV.
        </p>
      </div>

      {/* Upload zone */}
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
              <span className="file-size">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
            </div>
            <button
              className="remove-file"
              onClick={(e) => {
                e.stopPropagation();
                loading ? cancelProcess() : resetForm();
              }}
              title={loading ? 'Отменить' : 'Удалить файл'}
            >
              ✕
            </button>
          </div>
        ) : (
          <div className="upload-placeholder">
            <span className="upload-icon">📁</span>
            <p>Перетащите файл сюда или нажмите для выбора</p>
            <span className="upload-hint">Аудио и видео файлы</span>
          </div>
        )}
      </div>

      {/* Format selector */}
      {!loading && status !== 'done' && (
        <div className="format-selector">
          <label className="format-label">Тип контента</label>
          <div className="format-options">
            {FORMAT_OPTIONS.map(opt => (
              <button
                key={opt.value}
                className={`format-btn ${format === opt.value ? 'active' : ''}`}
                onClick={() => setFormat(opt.value)}
                type="button"
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Progress */}
      {loading && (
        <TranscriptionProgress
          progress={progress}
          onCancel={cancelProcess}
        />
      )}

      {/* Extracting indicator */}
      {status === 'extracting' && (
        <div className="extracting-indicator">
          <div className="extracting-spinner" />
          <span>Создаём выжимку через LLM...</span>
        </div>
      )}

      {/* Controls */}
      <div className="controls">
        <button
          className="btn-primary"
          onClick={startUnpack}
          disabled={!file || loading}
        >
          {loading
            ? status === 'extracting'
              ? '✨ Создаём выжимку...'
              : '⏳ Транскрибирую...'
            : '🚀 Распаковать'}
        </button>

        {status === 'done' && extraction && (
          <>
            <button className="btn-secondary" onClick={copyExtraction}>
              📋 Копировать
            </button>
            <button className="btn-secondary" onClick={downloadExtraction}>
              📥 Скачать .txt
            </button>
            <button className="btn-secondary" onClick={resetForm}>
              🔄 Новый файл
            </button>
          </>
        )}
      </div>

      {/* Error */}
      {error && (
        <div className="error-message" style={{ whiteSpace: 'pre-line' }}>
          ⚠️ {error}
        </div>
      )}

      {/* Extraction result */}
      {status === 'done' && extraction && (
        <div className="extraction-result">
          <div className="extraction-result-header">
            <h4>Выжимка</h4>
            <span className="extraction-format-badge">
              {FORMAT_OPTIONS.find(o => o.value === format)?.label || format}
            </span>
          </div>
          <textarea
            className="transcription-text"
            value={extraction}
            readOnly
            rows={14}
          />
        </div>
      )}

      {/* Logs */}
      {logs.length > 0 && (
        <div className="logs-section">
          <h4>Лог операций</h4>
          <div className="logs-container">
            {logs.map((log, i) => (
              <div key={i} className={`log-entry log-${log.type}`}>
                <span className="log-time">[{log.timestamp}]</span>
                <span className="log-message">{log.message}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* History */}
      <div className="saved-transcriptions">
        <div className="saved-transcriptions-header">
          <h3>История распаковок</h3>
          <button
            className="btn-refresh"
            onClick={() => setHistory(loadHistory())}
            title="Обновить"
          >
            🔄
          </button>
        </div>

        {history.length === 0 ? (
          <div className="no-transcriptions">История пуста</div>
        ) : (
          <div className="transcriptions-list">
            {history.map((item) => (
              <div key={item.id} className="transcription-item">
                <div className="transcription-item-header">
                  <div className="transcription-item-info">
                    <span className="transcription-filename">{item.filename}</span>
                    <span className="transcription-meta">
                      {item.formatLabel} • {new Date(item.date).toLocaleString('ru-RU')}
                    </span>
                  </div>
                  <div className="transcription-item-actions">
                    <button
                      className="btn-view"
                      onClick={() => setViewingItem(item)}
                      title="Просмотреть"
                    >
                      👁️
                    </button>
                    <button
                      className="btn-copy-item"
                      onClick={async () => {
                        try {
                          await navigator.clipboard.writeText(item.extraction);
                          addLog('Скопировано', 'success');
                        } catch {}
                      }}
                      title="Копировать"
                    >
                      📋
                    </button>
                    <button
                      className="btn-delete"
                      onClick={() => handleDeleteHistory(item.id)}
                      title="Удалить"
                      type="button"
                    >
                      🗑️
                    </button>
                  </div>
                </div>
                <div className="transcription-item-preview">
                  {item.extraction.substring(0, 200)}
                  {item.extraction.length > 200 && '...'}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* View modal */}
      {viewingItem && (
        <div className="confirm-modal-overlay" onClick={() => setViewingItem(null)}>
          <div className="view-transcription-modal" onClick={(e) => e.stopPropagation()}>
            <div className="view-transcription-header">
              <h3>{viewingItem.filename}</h3>
              <button
                className="close-view-modal"
                onClick={() => setViewingItem(null)}
                title="Закрыть"
              >
                ✕
              </button>
            </div>
            <div className="view-transcription-meta">
              <span>{viewingItem.formatLabel}</span>
              <span>{new Date(viewingItem.date).toLocaleString('ru-RU')}</span>
            </div>
            <div className="view-transcription-content">
              <textarea
                ref={textareaRef}
                className="view-transcription-text"
                value={viewingItem.extraction}
                readOnly
                style={{ minHeight: '400px', maxHeight: '60vh' }}
              />
            </div>
            <div className="view-transcription-actions">
              <button
                className="btn-secondary"
                onClick={async () => {
                  try { await navigator.clipboard.writeText(viewingItem.extraction); } catch {}
                }}
              >
                📋 Копировать
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default VideoUnpack;
