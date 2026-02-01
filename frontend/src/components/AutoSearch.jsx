import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { telegramAPI } from '../api/telegram';
import autoSearchAPI from '../api/autoSearch';
import './AutoSearch.css';
import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';
const WS_BASE_URL = import.meta.env.VITE_WS_URL || (API_BASE_URL.replace('http', 'ws'));

function AutoSearch() {
  const navigate = useNavigate();
  const [channels, setChannels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState(null);
  const [channelsExhausted, setChannelsExhausted] = useState(false);
  const [telegramAuthStatus, setTelegramAuthStatus] = useState(null);
  const [showAddModal, setShowAddModal] = useState(false);
  const [newChannelInput, setNewChannelInput] = useState('');
  const [addingChannel, setAddingChannel] = useState(false);
  const [sendingToExperts, setSendingToExperts] = useState({});
  const [successMessage, setSuccessMessage] = useState(null);

  // Search parameters
  const [searchParams, setSearchParams] = useState(() => {
    const saved = localStorage.getItem('autoSearchParams');
    return saved ? JSON.parse(saved) : { limit: 20, minSubscribers: 1000 };
  });
  const [showParamsModal, setShowParamsModal] = useState(false);
  const [tempParams, setTempParams] = useState(searchParams);

  // WebSocket scan state
  const [activeScanTask, setActiveScanTask] = useState(null); // {task_id, ws}
  const [scanProgress, setScanProgress] = useState({}); // {found_so_far, message, current_channel}
  const [scanningActive, setScanningActive] = useState(false);

  // Load channels and check Telegram auth on mount
  useEffect(() => {
    loadChannels();
    checkTelegramAuth();

    // Check for saved scan task on mount
    const savedTaskId = sessionStorage.getItem('scan_task_id');
    if (savedTaskId) {
      setScanningActive(true);
      connectScanWebSocket(savedTaskId);
    }

    // Cleanup on unmount
    return () => {
      if (activeScanTask?.ws) {
        activeScanTask.ws.close();
      }
    };
  }, []);
  
  // Save search params to localStorage when they change
  useEffect(() => {
    localStorage.setItem('autoSearchParams', JSON.stringify(searchParams));
  }, [searchParams]);

  const checkTelegramAuth = async () => {
    try {
      const status = await telegramAPI.getAuthStatus();
      setTelegramAuthStatus(status);
    } catch (err) {
      console.warn('Could not check Telegram auth status:', err);
      setTelegramAuthStatus({ authorized: false });
    }
  };

  const loadChannels = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await autoSearchAPI.listChannels();
      setChannels(data.channels || []);
    } catch (err) {
      console.error('Error loading channels:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки каналов';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleAddChannel = async () => {
    if (!newChannelInput.trim()) {
      return;
    }

    setAddingChannel(true);
    setError(null);

    try {
      const channel = await autoSearchAPI.addChannel(newChannelInput.trim());
      setChannels([channel, ...channels]);
      setChannelsExhausted(false);
      setNewChannelInput('');
      setShowAddModal(false);
    } catch (err) {
      console.error('Error adding channel:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка добавления канала';
      setError(errorMsg);
    } finally {
      setAddingChannel(false);
    }
  };

  const handleDeleteChannel = async (channelId) => {
    try {
      await autoSearchAPI.deleteChannel(channelId);
      setChannels(channels.filter(ch => ch.id !== channelId));
    } catch (err) {
      console.error('Error deleting channel:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка удаления канала';
      setError(errorMsg);
    }
  };

  const connectScanWebSocket = (taskId) => {
    const wsUrl = `${WS_BASE_URL}/api/v1/auto-search/ws/${taskId}`;
    const websocket = new WebSocket(wsUrl);

    websocket.onopen = () => {
      console.log('[WS] Connected to scan:', taskId);
    };

    websocket.onmessage = async (event) => {
      const data = JSON.parse(event.data);

      if (data.type === 'progress') {
        setScanProgress({
          found_so_far: data.found_so_far,
          message: data.message,
          current_channel: data.current_channel
        });

      } else if (data.type === 'completed') {
        setScanProgress({ message: data.message });

        // Load updated channel list
        await loadChannels();

        // Cleanup
        setActiveScanTask(null);
        setScanningActive(false);
        setScanProgress({});
        sessionStorage.removeItem('scan_task_id');

      } else if (data.type === 'error') {
        setError(data.error);
        setActiveScanTask(null);
        setScanningActive(false);
        sessionStorage.removeItem('scan_task_id');

      } else if (data.type === 'cancelled') {
        setActiveScanTask(null);
        setScanningActive(false);
        setScanProgress({});
        sessionStorage.removeItem('scan_task_id');
      }
    };

    websocket.onerror = (error) => {
      console.error('WS error:', error);
    };

    websocket.onclose = (event) => {
      if (event.code === 1008) {
        setError('Задача сканирования не найдена');
        setActiveScanTask(null);
        setScanningActive(false);
        sessionStorage.removeItem('scan_task_id');
      }
    };

    setActiveScanTask({ task_id: taskId, ws: websocket });
  };

  const handleStartScan = async () => {
    if (activeScanTask) {
      setError('Уже выполняется сканирование');
      return;
    }

    if (channels.length === 0) {
      setError('Добавьте хотя бы один канал для начала поиска');
      return;
    }

    // Check Telegram auth first
    if (!telegramAuthStatus?.authorized) {
      setError(
        <span>
          Вы не авторизованы в Telegram. Пожалуйста, перейдите в{' '}
          <a
            href="/settings"
            style={{ color: '#0088cc', textDecoration: 'underline', fontWeight: 'bold' }}
            onClick={(e) => {
              e.preventDefault();
              navigate('/settings');
            }}
          >
            Настройки
          </a>
          {' '}и авторизуйтесь в Telegram.
        </span>
      );
      return;
    }

    setError(null);
    setScanningActive(true);

    try {
      const response = await autoSearchAPI.startScan({
        limit: searchParams.limit,
        min_subscribers: searchParams.minSubscribers
      });

      const { task_id } = response;

      // Save task ID to sessionStorage
      sessionStorage.setItem('scan_task_id', task_id);

      // Connect to WebSocket
      connectScanWebSocket(task_id);

    } catch (err) {
      const statusCode = err.response?.status;
      const errorMsg = err.response?.data?.detail || err.message;

      if (statusCode === 403) {
        setError(
          <span>
            Telegram сессия не авторизована. Перейдите в{' '}
            <a
              href="/settings"
              style={{ color: '#0088cc', textDecoration: 'underline', fontWeight: 'bold', cursor: 'pointer' }}
              onClick={(e) => {
                e.preventDefault();
                navigate('/settings');
              }}
            >
              Настройки
            </a>
            {' '}и авторизуйтесь в Telegram, затем повторите попытку.
          </span>
        );
      } else if (statusCode === 429) {
        setError('Превышен лимит одновременных сканирований (максимум 3)');
      } else {
        setError(errorMsg);
      }
      setScanningActive(false);
    }
  };

  const handleCancelScan = () => {
    if (activeScanTask?.ws) {
      try {
        activeScanTask.ws.send(JSON.stringify({ action: 'cancel' }));
      } catch (e) {
        console.error('Error sending cancel:', e);
      }
      activeScanTask.ws.close();
    }

    setActiveScanTask(null);
    setScanningActive(false);
    setScanProgress({});
    sessionStorage.removeItem('scan_task_id');
  };

  const handleSendToExperts = async (channel) => {
    // Проверка: у канала должен быть title (он станет именем эксперта)
    if (!channel.title || !channel.title.trim()) {
      setError('Невозможно создать эксперта: у канала отсутствует название');
      return;
    }

    // Устанавливаем флаг загрузки для конкретного канала
    setSendingToExperts(prev => ({ ...prev, [channel.id]: true }));
    setError(null);
    setSuccessMessage(null);

    try {
      // Подготовка данных для создания эксперта
      const expertData = {
        name: channel.title.trim(),
        description: channel.description?.trim() || null,
        telegram: channel.channel ? `@${channel.channel.replace('@', '')}` : null,
        youtube: null,
        niche: null,
        priority: null
      };

      // Создание эксперта через API
      const token = localStorage.getItem('token');
      const response = await axios.post(`${API_BASE_URL}/api/v1/experts`, expertData, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });

      // Показать сообщение об успехе
      setSuccessMessage(`Эксперт "${channel.title}" успешно создан`);

      // Автоматически скрыть сообщение через 5 секунд
      setTimeout(() => {
        setSuccessMessage(null);
      }, 5000);

      console.log('Expert created:', response.data);
    } catch (err) {
      console.error('Error creating expert from channel:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка создания эксперта';
      setError(errorMsg);
    } finally {
      // Сбрасываем флаг загрузки
      setSendingToExperts(prev => ({ ...prev, [channel.id]: false }));
    }
  };

  const handleScan = async () => {
    if (channels.length === 0) {
      setError('Добавьте хотя бы один канал для начала поиска');
      return;
    }

    // Check Telegram auth first
    if (!telegramAuthStatus?.authorized) {
      setError(
        <span>
          Вы не авторизованы в Telegram. Пожалуйста, перейдите в{' '}
          <a
            href="/settings"
            style={{ color: '#0088cc', textDecoration: 'underline', fontWeight: 'bold' }}
            onClick={(e) => {
              e.preventDefault();
              navigate('/settings');
            }}
          >
            Настройки
          </a>
          {' '}и авторизуйтесь в Telegram.
        </span>
      );
      return;
    }

    setScanning(true);
    setError(null);

    try {
      const data = await autoSearchAPI.scan(searchParams.limit, searchParams.minSubscribers);
      setChannels(data.channels || []);

      // Check if channels are exhausted
      if (data.channels_exhausted) {
        setChannelsExhausted(true);
      } else {
        setChannelsExhausted(false);
      }
    } catch (err) {
      console.error('Scan error:', err);
      const statusCode = err.response?.status;
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка сканирования';

      if (statusCode === 403) {
        setError(
          <span>
            Telegram сессия не авторизована. Перейдите в{' '}
            <a
              href="/settings"
              style={{ color: '#0088cc', textDecoration: 'underline', fontWeight: 'bold', cursor: 'pointer' }}
              onClick={(e) => {
                e.preventDefault();
                navigate('/settings');
              }}
            >
              Настройки
            </a>
            {' '}и авторизуйтесь в Telegram, затем повторите попытку.
          </span>
        );
      } else {
        setError(errorMsg);
      }
    } finally {
      setScanning(false);
    }
  };
  
  const handleOpenParamsModal = () => {
    setTempParams(searchParams);
    setShowParamsModal(true);
  };
  
  const handleSaveParams = () => {
    setSearchParams(tempParams);
    setShowParamsModal(false);
  };

  // Format number with spaces (e.g., 1 234 567)
  const formatNumber = (num) => {
    if (num === null || num === undefined) return '—';
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  };
  
  // Format engagement as percentage
  const formatEngagement = (engagement) => {
    if (engagement === null || engagement === undefined) return '—';
    return `${engagement.toFixed(2)}%`;
  };
  
  // Format date as DD.MM.YYYY HH:mm
  const formatDate = (dateStr) => {
    if (!dateStr) return '—';
    const date = new Date(dateStr);
    const day = String(date.getDate()).padStart(2, '0');
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const year = date.getFullYear();
    const hours = String(date.getHours()).padStart(2, '0');
    const minutes = String(date.getMinutes()).padStart(2, '0');
    return `${day}.${month}.${year} ${hours}:${minutes}`;
  };

  // Channel status icon component
  const ChannelStatusIcon = ({ channel, isScanning }) => {
    if (isScanning && !channel.is_scanned) {
      return <span className="status-icon scanning" title="Сканируется">🔵</span>;
    }

    if (channel.is_scanned) {
      return <span className="status-icon scanned" title="Сканирование завершено">🟢</span>;
    }

    return <span className="status-icon unscanned" title="Не сканировался">⚪</span>;
  };

  if (loading) {
    return (
      <div className="auto-search-container">
        <div className="auto-search-loading">
          <span className="spinner"></span>
          <span>Загрузка...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="auto-search-container">
      <div className="auto-search-header">
        <h1 className="auto-search-title">Авто-Поиск каналов</h1>
        <p className="auto-search-description">
          Добавьте Telegram каналы и нажмите «Начать поиск». Система найдёт похожие каналы и соберёт статистику (до 20 каналов).
        </p>
      </div>

      {/* Telegram auth status */}
      {telegramAuthStatus !== null && !telegramAuthStatus.authorized && (
        <div className="auto-search-warning">
          <span className="warning-icon">⚠️</span>
          <span>
            Вы не авторизованы в Telegram.{' '}
            <a
              href="/settings"
              onClick={(e) => {
                e.preventDefault();
                navigate('/settings');
              }}
            >
              Авторизоваться
            </a>
          </span>
        </div>
      )}

      {/* Error message */}
      {error && (
        <div className="auto-search-error">
          <span className="error-icon">❌</span>
          <span>{error}</span>
        </div>
      )}

      {/* Channels exhausted warning */}
      {channelsExhausted && (
        <div className="auto-search-warning">
          <span className="warning-icon">⚠️</span>
          <span>
            Похожие каналы закончились. Добавьте новые seed-каналы для продолжения поиска или увеличьте количество каналов в параметрах поиска.
          </span>
        </div>
      )}

      {/* Success message */}
      {successMessage && (
        <div className="auto-search-success">
          <span className="success-icon">✅</span>
          <span>{successMessage}</span>
        </div>
      )}

      <div className="auto-search-content">
        {/* Actions bar */}
        <div className="auto-search-actions">
          <button
            className="auto-search-add-button"
            onClick={() => setShowAddModal(true)}
          >
            + Добавить канал
          </button>
          <button
            className="auto-search-params-button"
            onClick={handleOpenParamsModal}
          >
            ⚙️ Параметры поиска
          </button>
          <button
            className="auto-search-scan-button"
            onClick={handleStartScan}
            disabled={scanningActive || channels.length === 0 || !telegramAuthStatus?.authorized}
          >
            {scanningActive ? (
              <>
                <span className="spinner"></span>
                Сканирование...
              </>
            ) : (
              '🔍 Начать поиск'
            )}
          </button>
        </div>

        {/* Scan progress bar */}
        {activeScanTask && (
          <div className="scan-progress-bar">
            <span>{scanProgress.message || 'Сканирование...'}</span>
            <span>Найдено: {scanProgress.found_so_far || 0}</span>
            <button onClick={handleCancelScan} className="cancel-scan-button">Отменить</button>
          </div>
        )}

        {/* Channels table */}
        <div className="auto-search-table-container">
          {channels.length === 0 ? (
            <div className="auto-search-empty">
              <p>Нет каналов. Добавьте канал для начала.</p>
            </div>
          ) : (
            <div className="auto-search-table-wrapper">
              <table className="auto-search-table">
                <thead>
                  <tr>
                    <th>Статус</th>
                    <th>#</th>
                    <th>Канал</th>
                    <th>Название</th>
                    <th>Описание</th>
                    <th>Подписчики</th>
                    <th>Просмотры посл. поста</th>
                    <th>Вовлеченность</th>
                    <th>Действия</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {channels.map((channel, index) => (
                    <tr key={channel.id}>
                      <td className="cell-status">
                        <ChannelStatusIcon
                          channel={channel}
                          isScanning={scanningActive}
                        />
                      </td>
                      <td className="cell-number">{index + 1}</td>
                      <td className="cell-channel">
                        <a
                          href={`https://t.me/${channel.channel.replace('@', '')}`}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          @{channel.channel.replace('@', '')}
                        </a>
                      </td>
                      <td className="cell-title">{channel.title || '—'}</td>
                      <td className="cell-description">
                        {channel.description ? (
                          <div className="description-wrapper">
                            <span className="description-icon">📝</span>
                            <div className="description-tooltip">
                              {channel.description}
                            </div>
                          </div>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="cell-subscribers">{formatNumber(channel.subscribers)}</td>
                      <td className="cell-views">{formatNumber(channel.last_post_views)}</td>
                      <td className="cell-engagement">{formatEngagement(channel.engagement)}</td>
                      <td className="cell-send-to-experts">
                        <button
                          className="send-to-experts-button"
                          onClick={() => handleSendToExperts(channel)}
                          disabled={sendingToExperts[channel.id] || !channel.title}
                          title={!channel.title ? "Невозможно создать эксперта: нет названия канала" : "Отправить в Подбор эксперта"}
                        >
                          {sendingToExperts[channel.id] ? (
                            <span className="spinner-small"></span>
                          ) : (
                            '→'
                          )}
                        </button>
                      </td>
                      <td className="cell-actions">
                        <button
                          className="delete-button"
                          onClick={() => handleDeleteChannel(channel.id)}
                          title="Удалить канал"
                        >
                          ×
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Add channel modal */}
      {showAddModal && (
        <div className="modal-overlay" onClick={() => setShowAddModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Добавить канал</h2>
              <button className="modal-close" onClick={() => setShowAddModal(false)}>×</button>
            </div>
            <div className="modal-body">
              <label htmlFor="channel-input">Ссылка или username канала:</label>
              <input
                id="channel-input"
                type="text"
                className="modal-input"
                value={newChannelInput}
                onChange={(e) => setNewChannelInput(e.target.value)}
                placeholder="@channel или https://t.me/channel"
                onKeyPress={(e) => {
                  if (e.key === 'Enter') {
                    handleAddChannel();
                  }
                }}
                autoFocus
              />
            </div>
            <div className="modal-footer">
              <button
                className="modal-button modal-button-secondary"
                onClick={() => setShowAddModal(false)}
                disabled={addingChannel}
              >
                Отмена
              </button>
              <button
                className="modal-button modal-button-primary"
                onClick={handleAddChannel}
                disabled={addingChannel || !newChannelInput.trim()}
              >
                {addingChannel ? 'Добавление...' : 'Добавить'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Search params modal */}
      {showParamsModal && (
        <div className="modal-overlay" onClick={() => setShowParamsModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Параметры поиска</h2>
              <button className="modal-close" onClick={() => setShowParamsModal(false)}>×</button>
            </div>
            <div className="modal-body">
              <div className="params-field">
                <label htmlFor="limit-input">Максимум каналов для поиска:</label>
                <input
                  id="limit-input"
                  type="number"
                  className="modal-input"
                  value={tempParams.limit}
                  onChange={(e) => setTempParams({ ...tempParams, limit: parseInt(e.target.value) || 1 })}
                  min="1"
                  max="50"
                />
                <span className="params-hint">От 1 до 50 каналов</span>
              </div>
              <div className="params-field">
                <label htmlFor="minsubscribers-input">Минимум подписчиков:</label>
                <input
                  id="minsubscribers-input"
                  type="number"
                  className="modal-input"
                  value={tempParams.minSubscribers}
                  onChange={(e) => setTempParams({ ...tempParams, minSubscribers: parseInt(e.target.value) || 0 })}
                  min="0"
                />
                <span className="params-hint">Фильтр по количеству подписчиков (0 = без фильтра)</span>
              </div>
            </div>
            <div className="modal-footer">
              <button
                className="modal-button modal-button-secondary"
                onClick={() => setShowParamsModal(false)}
              >
                Отмена
              </button>
              <button
                className="modal-button modal-button-primary"
                onClick={handleSaveParams}
              >
                Сохранить
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default AutoSearch;
