import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { telegramAPI } from '../api/telegram';
import autoSearchAPI from '../api/autoSearch';
import './AutoSearch.css';
import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';
const WS_BASE_URL = import.meta.env.VITE_WS_URL || (API_BASE_URL.replace('http', 'ws'));

const FOLDER_COLORS = [
  '#0088cc', '#4caf50', '#ff9800', '#e91e63',
  '#9c27b0', '#00bcd4', '#ff5722', '#607d8b',
];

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
  const [channelSearchQuery, setChannelSearchQuery] = useState('');

  // Folders state
  const [folders, setFolders] = useState([]);
  const [selectedFolderId, setSelectedFolderId] = useState(null); // null = "All channels"
  const [creatingFolder, setCreatingFolder] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');
  const [editingFolderId, setEditingFolderId] = useState(null);
  const [editFolderName, setEditFolderName] = useState('');
  const [folderContextMenu, setFolderContextMenu] = useState(null); // {folderId, x, y}
  const contextMenuRef = useRef(null);

  // Search parameters
  const [searchParams, setSearchParams] = useState(() => {
    const saved = localStorage.getItem('autoSearchParams');
    return saved ? JSON.parse(saved) : { limit: 20, minSubscribers: 1000, maxSubscribers: 0 };
  });
  const [showParamsModal, setShowParamsModal] = useState(false);
  const [tempParams, setTempParams] = useState(searchParams);

  // WebSocket scan state
  const [activeScanTask, setActiveScanTask] = useState(null);
  const [scanProgress, setScanProgress] = useState({});
  const [scanningActive, setScanningActive] = useState(false);
  const [scanFolderId, setScanFolderId] = useState(null);
  const wsRef = useRef(null);

  // Load channels and folders on mount
  useEffect(() => {
    loadFolders();
    loadChannels();
    checkTelegramAuth();

    const savedTaskId = sessionStorage.getItem('scan_task_id');
    if (savedTaskId) {
      setScanningActive(true);
      const savedFolderId = sessionStorage.getItem('scan_folder_id');
      setScanFolderId(savedFolderId === 'null' ? null : savedFolderId);
      connectScanWebSocket(savedTaskId);
    }

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  // Reload channels when folder changes
  useEffect(() => {
    loadChannels(selectedFolderId);
    setChannelSearchQuery('');
  }, [selectedFolderId]);

  // Save search params
  useEffect(() => {
    localStorage.setItem('autoSearchParams', JSON.stringify(searchParams));
  }, [searchParams]);

  // Close context menu on outside click
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (contextMenuRef.current && !contextMenuRef.current.contains(e.target)) {
        setFolderContextMenu(null);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const checkTelegramAuth = async () => {
    try {
      const status = await telegramAPI.getAuthStatus();
      setTelegramAuthStatus(status);
    } catch (err) {
      console.warn('Could not check Telegram auth status:', err);
      setTelegramAuthStatus({ authorized: false });
    }
  };

  const loadFolders = async () => {
    try {
      const data = await autoSearchAPI.listFolders();
      setFolders(data);
    } catch (err) {
      console.error('Error loading folders:', err);
    }
  };

  const loadChannels = async (folderId = selectedFolderId) => {
    setLoading(true);
    setError(null);
    try {
      const data = await autoSearchAPI.listChannels(folderId);
      setChannels(data.channels || []);
    } catch (err) {
      console.error('Error loading channels:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки каналов';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  // --- Folder handlers ---

  const handleCreateFolder = async () => {
    if (!newFolderName.trim()) return;

    try {
      const color = FOLDER_COLORS[folders.length % FOLDER_COLORS.length];
      await autoSearchAPI.createFolder(newFolderName.trim(), color);
      setNewFolderName('');
      setCreatingFolder(false);
      await loadFolders();
    } catch (err) {
      console.error('Error creating folder:', err);
      setError(err.response?.data?.detail || 'Ошибка создания папки');
    }
  };

  const handleRenameFolder = async (folderId) => {
    if (!editFolderName.trim()) return;
    try {
      await autoSearchAPI.updateFolder(folderId, { name: editFolderName.trim() });
      setEditingFolderId(null);
      setEditFolderName('');
      await loadFolders();
    } catch (err) {
      console.error('Error renaming folder:', err);
      setError(err.response?.data?.detail || 'Ошибка переименования папки');
    }
  };

  const handleDeleteFolder = async (folderId) => {
    try {
      await autoSearchAPI.deleteFolder(folderId);
      if (selectedFolderId === folderId) {
        setSelectedFolderId(null);
      }
      setFolderContextMenu(null);
      await loadFolders();
      await loadChannels(selectedFolderId === folderId ? null : selectedFolderId);
    } catch (err) {
      console.error('Error deleting folder:', err);
      setError(err.response?.data?.detail || 'Ошибка удаления папки');
    }
  };

  const handleFolderContextMenu = (e, folderId) => {
    e.preventDefault();
    setFolderContextMenu({ folderId, x: e.clientX, y: e.clientY });
  };

  // --- Channel handlers ---

  const handleAddChannel = async () => {
    if (!newChannelInput.trim()) return;

    setAddingChannel(true);
    setError(null);

    try {
      const channel = await autoSearchAPI.addChannel(newChannelInput.trim(), selectedFolderId);
      setChannels([channel, ...channels]);
      setChannelsExhausted(false);
      setNewChannelInput('');
      setShowAddModal(false);
      await loadFolders(); // refresh counts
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
      await loadFolders(); // refresh counts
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
        await loadChannels();
        await loadFolders();
        setActiveScanTask(null);
        setScanningActive(false);
        setScanFolderId(null);
        setScanProgress({});
        sessionStorage.removeItem('scan_task_id');
        sessionStorage.removeItem('scan_folder_id');

      } else if (data.type === 'error') {
        setError(data.error);
        setActiveScanTask(null);
        setScanningActive(false);
        setScanFolderId(null);
        sessionStorage.removeItem('scan_task_id');
        sessionStorage.removeItem('scan_folder_id');

      } else if (data.type === 'cancelled') {
        setActiveScanTask(null);
        setScanningActive(false);
        setScanFolderId(null);
        setScanProgress({});
        sessionStorage.removeItem('scan_task_id');
        sessionStorage.removeItem('scan_folder_id');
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
        setScanFolderId(null);
        sessionStorage.removeItem('scan_task_id');
        sessionStorage.removeItem('scan_folder_id');
      }
    };

    wsRef.current = websocket;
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
    setScanFolderId(selectedFolderId);

    try {
      const response = await autoSearchAPI.startScan({
        limit: searchParams.limit,
        min_subscribers: searchParams.minSubscribers,
        max_subscribers: searchParams.maxSubscribers,
        folder_id: selectedFolderId
      });

      const { task_id } = response;
      sessionStorage.setItem('scan_task_id', task_id);
      sessionStorage.setItem('scan_folder_id', String(selectedFolderId));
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
      setScanFolderId(null);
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

    wsRef.current = null;
    setActiveScanTask(null);
    setScanningActive(false);
    setScanFolderId(null);
    setScanProgress({});
    sessionStorage.removeItem('scan_task_id');
    sessionStorage.removeItem('scan_folder_id');
  };

  const handleSendToExperts = async (channel) => {
    if (!channel.title || !channel.title.trim()) {
      setError('Невозможно создать эксперта: у канала отсутствует название');
      return;
    }

    setSendingToExperts(prev => ({ ...prev, [channel.id]: true }));
    setError(null);
    setSuccessMessage(null);

    try {
      const expertData = {
        name: channel.title.trim(),
        description: channel.description?.trim() || null,
        telegram: channel.channel ? `@${channel.channel.replace('@', '')}` : null,
        youtube: null,
        niche: null,
        priority: null
      };

      const token = localStorage.getItem('token');
      const response = await axios.post(`${API_BASE_URL}/api/v1/experts`, expertData, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });

      setSuccessMessage(`Эксперт "${channel.title}" успешно создан`);
      setTimeout(() => {
        setSuccessMessage(null);
      }, 5000);

      console.log('Expert created:', response.data);
    } catch (err) {
      console.error('Error creating expert from channel:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка создания эксперта';
      setError(errorMsg);
    } finally {
      setSendingToExperts(prev => ({ ...prev, [channel.id]: false }));
    }
  };

  const handleScan = async () => {
    if (channels.length === 0) {
      setError('Добавьте хотя бы один канал для начала поиска');
      return;
    }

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
      const data = await autoSearchAPI.scan(searchParams.limit, searchParams.minSubscribers, searchParams.maxSubscribers);
      setChannels(data.channels || []);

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
    setSearchParams({
      ...tempParams,
      limit: tempParams.limit === '' ? 1 : tempParams.limit,
      minSubscribers: tempParams.minSubscribers === '' ? 0 : tempParams.minSubscribers,
      maxSubscribers: tempParams.maxSubscribers === '' ? 0 : tempParams.maxSubscribers,
    });
    setShowParamsModal(false);
  };

  // Format helpers
  const formatNumber = (num) => {
    if (num === null || num === undefined) return '—';
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  };

  const formatEngagement = (engagement) => {
    if (engagement === null || engagement === undefined) return '—';
    return `${engagement.toFixed(2)}%`;
  };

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

  const ChannelStatusIcon = ({ channel, isScanning }) => {
    if (isScanning && !channel.is_scanned) {
      return <span className="status-dot scanning" title="Сканируется" />;
    }
    if (channel.is_scanned) {
      return <span className="status-dot scanned" title="Сканирование завершено" />;
    }
    return <span className="status-dot unscanned" title="Не сканировался" />;
  };

  // Computed values
  const totalChannelCount = folders.reduce((sum, f) => sum + (f.channel_count || 0), 0);

  const filteredChannels = channelSearchQuery.trim()
    ? channels.filter(ch => {
        const q = channelSearchQuery.toLowerCase();
        return (
          (ch.channel && ch.channel.toLowerCase().includes(q)) ||
          (ch.title && ch.title.toLowerCase().includes(q)) ||
          (ch.description && ch.description.toLowerCase().includes(q))
        );
      })
    : channels;

  // Get active folder name for header
  const activeFolderName = selectedFolderId
    ? folders.find(f => f.id === selectedFolderId)?.name || 'Папка'
    : 'Все каналы';

  if (loading && channels.length === 0) {
    return (
      <div className="auto-search-container">
        <div className="auto-search-loading">
          <div className="spinner"></div>
          <span>Загрузка каналов...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="auto-search-container">
      {/* Header: title + action buttons */}
      <div className="auto-search-header">
        <h1 className="auto-search-title">Авто-Поиск</h1>
        <div className="header-actions">
          <button
            className="auto-search-add-button"
            onClick={() => setShowAddModal(true)}
          >
            + Добавить
          </button>
          <button
            className="auto-search-params-button"
            onClick={handleOpenParamsModal}
          >
            <span className="params-icon">
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
                <circle cx="8" cy="8" r="3" />
                <path d="M8 1v2M8 13v2M1 8h2M13 8h2M3.05 3.05l1.41 1.41M11.54 11.54l1.41 1.41M3.05 12.95l1.41-1.41M11.54 4.46l1.41-1.41" />
              </svg>
            </span>
            Настройки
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
              <>
                <span className="scan-icon">
                  <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
                    <circle cx="7" cy="7" r="5" />
                    <path d="M11 11l3.5 3.5" />
                  </svg>
                </span>
                Начать поиск
              </>
            )}
          </button>
        </div>
      </div>

      {/* Telegram auth status */}
      {telegramAuthStatus !== null && !telegramAuthStatus.authorized && (
        <div className="auto-search-warning">
          <span className="alert-icon-indicator warning" />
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
          <span className="alert-icon-indicator error" />
          <span>{error}</span>
        </div>
      )}

      {/* Channels exhausted warning */}
      {channelsExhausted && (
        <div className="auto-search-warning">
          <span className="alert-icon-indicator warning" />
          <span>
            Похожие каналы закончились. Добавьте новые seed-каналы для продолжения поиска.
          </span>
        </div>
      )}

      {/* Success message */}
      {successMessage && (
        <div className="auto-search-success">
          <span className="alert-icon-indicator success" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Horizontal folder tabs bar */}
      <div className="folder-tabs-bar">
        <div className="folder-tabs">
          {/* "All channels" tab */}
          <button
            className={`folder-tab ${selectedFolderId === null ? 'active' : ''}`}
            onClick={() => setSelectedFolderId(null)}
          >
            <span className="folder-color-dot" style={{ background: '#8e8e93' }} />
            Все каналы
            <span className="tab-count">{totalChannelCount}</span>
          </button>

          {/* Folder tabs */}
          {folders.map(folder => (
            <button
              key={folder.id}
              className={`folder-tab ${selectedFolderId === folder.id ? 'active' : ''}`}
              onClick={() => {
                setSelectedFolderId(folder.id);
                setFolderContextMenu(null);
              }}
              onContextMenu={(e) => handleFolderContextMenu(e, folder.id)}
            >
              {editingFolderId === folder.id ? (
                <input
                  className="folder-rename-input"
                  value={editFolderName}
                  onChange={(e) => setEditFolderName(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleRenameFolder(folder.id);
                    if (e.key === 'Escape') { setEditingFolderId(null); setEditFolderName(''); }
                  }}
                  onBlur={() => handleRenameFolder(folder.id)}
                  autoFocus
                  onClick={(e) => e.stopPropagation()}
                />
              ) : (
                <>
                  <span className="folder-color-dot" style={{ background: folder.color || '#666' }} />
                  {folder.name}
                  <span className="tab-count">{folder.channel_count}</span>
                </>
              )}
            </button>
          ))}

          {/* Add folder tab */}
          {creatingFolder ? (
            <div className="creating-tab">
              <input
                className="folder-create-input"
                value={newFolderName}
                onChange={(e) => setNewFolderName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') handleCreateFolder();
                  if (e.key === 'Escape') { setCreatingFolder(false); setNewFolderName(''); }
                }}
                onBlur={() => {
                  if (newFolderName.trim()) handleCreateFolder();
                  else { setCreatingFolder(false); setNewFolderName(''); }
                }}
                placeholder="Название..."
                autoFocus
              />
            </div>
          ) : (
            <button
              className="add-folder-tab"
              onClick={() => setCreatingFolder(true)}
              title="Новая папка"
            >
              +
            </button>
          )}
        </div>

        {/* Channel search */}
        <div className="channel-search-wrapper">
          <svg className="channel-search-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
            <circle cx="7" cy="7" r="4.5" />
            <path d="M10.5 10.5l3 3" />
          </svg>
          <input
            className="channel-search-input"
            type="text"
            placeholder="Поиск по списку..."
            value={channelSearchQuery}
            onChange={(e) => setChannelSearchQuery(e.target.value)}
          />
          {channelSearchQuery && (
            <button
              className="channel-search-clear"
              onClick={() => setChannelSearchQuery('')}
            >
              ×
            </button>
          )}
        </div>
      </div>

      {/* Scan progress bar */}
      {activeScanTask && (
        <div className="scan-progress-bar">
          <div className="progress-info">
            <span className="progress-pulse-dot" />
            <span className="progress-folder">{folders.find(f => f.id === scanFolderId)?.name || 'Все каналы'}</span>
            <span className="progress-separator">·</span>
            <span className="progress-message">{scanProgress.message || 'Сканирование...'}</span>
          </div>
          <div className="progress-right">
            <span className="progress-count-badge">Найдено: <strong>{scanProgress.found_so_far || 0}</strong></span>
            <button onClick={handleCancelScan} className="cancel-scan-button">Отменить</button>
          </div>
        </div>
      )}

      {/* Channels table */}
      <div className="auto-search-table-container">
        {channels.length === 0 ? (
          <div className="auto-search-empty">
            <div className="empty-icon" />
            <p className="empty-title">
              {selectedFolderId ? 'Папка пуста' : 'Нет каналов'}
            </p>
            <p className="empty-subtitle">
              {selectedFolderId
                ? 'Добавьте канал в эту папку для начала поиска'
                : 'Добавьте Telegram канал, чтобы начать поиск похожих'}
            </p>
          </div>
        ) : filteredChannels.length === 0 ? (
          <div className="auto-search-empty">
            <p className="empty-title">Ничего не найдено</p>
            <p className="empty-subtitle">Попробуйте изменить поисковый запрос</p>
          </div>
        ) : (
          <div className="auto-search-table-wrapper">
            <table className="auto-search-table">
              <thead>
                <tr>
                  <th className="cell-status">Статус</th>
                  <th className="cell-number">#</th>
                  <th className="cell-channel">Канал</th>
                  <th className="cell-title">Название</th>
                  <th className="cell-description">Описание</th>
                  <th className="cell-subscribers">Подписчики</th>
                  <th className="cell-views">Просмотры посл. поста</th>
                  <th className="cell-engagement">Вовлеченность</th>
                  <th className="cell-send-to-experts">Действия</th>
                  <th className="cell-actions"></th>
                </tr>
              </thead>
              <tbody>
                {filteredChannels.map((channel, index) => (
                  <tr key={channel.id}>
                    <td className="cell-status">
                      <ChannelStatusIcon
                        channel={channel}
                        isScanning={scanningActive && (scanFolderId === selectedFolderId || scanFolderId === null)}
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
                          <span className="description-icon">
                            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                              <path d="M3 4h10M3 8h7M3 12h5" />
                            </svg>
                          </span>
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

      {/* Folder context menu */}
      {folderContextMenu && (
        <div
          ref={contextMenuRef}
          className="folder-context-menu"
          style={{ top: folderContextMenu.y, left: folderContextMenu.x }}
        >
          <div
            className="context-menu-item"
            onClick={() => {
              const folder = folders.find(f => f.id === folderContextMenu.folderId);
              setEditingFolderId(folderContextMenu.folderId);
              setEditFolderName(folder?.name || '');
              setFolderContextMenu(null);
            }}
          >
            Переименовать
          </div>
          <div
            className="context-menu-item context-menu-item-danger"
            onClick={() => handleDeleteFolder(folderContextMenu.folderId)}
          >
            Удалить
          </div>
        </div>
      )}

      {/* Add channel modal */}
      {showAddModal && (
        <div className="modal-overlay" onClick={() => setShowAddModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Добавить канал{selectedFolderId ? ` в "${activeFolderName}"` : ''}</h2>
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
                  onChange={(e) => setTempParams({ ...tempParams, limit: e.target.value === '' ? '' : parseInt(e.target.value) || 1 })}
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
                  onChange={(e) => setTempParams({ ...tempParams, minSubscribers: e.target.value === '' ? '' : parseInt(e.target.value) })}
                  min="0"
                />
                <span className="params-hint">Фильтр по минимальному количеству подписчиков (0 = без фильтра)</span>
              </div>
              <div className="params-field">
                <label htmlFor="maxsubscribers-input">Максимум подписчиков:</label>
                <input
                  id="maxsubscribers-input"
                  type="number"
                  className="modal-input"
                  value={tempParams.maxSubscribers}
                  onChange={(e) => setTempParams({ ...tempParams, maxSubscribers: e.target.value === '' ? '' : parseInt(e.target.value) })}
                  min="0"
                />
                <span className="params-hint">Фильтр по максимальному количеству подписчиков (0 = без фильтра)</span>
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
