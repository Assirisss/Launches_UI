import React, { useState, useEffect, useCallback } from 'react';
import trendsAPI from '../api/trends';
import { authAPI } from '../api/auth';
import './TrendSearch.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

function TrendSearch() {
  const [activeTab, setActiveTab] = useState('posts');

  // Posts state
  const [posts, setPosts] = useState([]);
  const [postsTotal, setPostsTotal] = useState(0);
  const [postsOffset, setPostsOffset] = useState(0);
  const [postsLoading, setPostsLoading] = useState(false);
  const [selectedTopic, setSelectedTopic] = useState('');
  const [selectedChannel, setSelectedChannel] = useState('');
  const [selectedPost, setSelectedPost] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  // Topics state
  const [topics, setTopics] = useState([]);
  const [newTopic, setNewTopic] = useState('');
  const [addingTopic, setAddingTopic] = useState(false);

  // Channels state
  const [channels, setChannels] = useState([]);
  const [newChannel, setNewChannel] = useState('');
  const [addingChannel, setAddingChannel] = useState(false);

  // General
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [status, setStatus] = useState(null);

  // Load data on mount
  useEffect(() => {
    loadTopics();
    loadChannels();
    loadPosts();
    loadStatus();
  }, []);

  // Clear success after 3s
  useEffect(() => {
    if (success) {
      const t = setTimeout(() => setSuccess(null), 3000);
      return () => clearTimeout(t);
    }
  }, [success]);

  const loadStatus = async () => {
    try {
      const data = await trendsAPI.getStatus();
      setStatus(data);
    } catch (err) {
      console.warn('Could not load trends status:', err);
    }
  };

  const loadTopics = async () => {
    try {
      const data = await trendsAPI.listTopics();
      setTopics(data);
    } catch (err) {
      console.error('Error loading topics:', err);
    }
  };

  const loadChannels = async () => {
    try {
      const data = await trendsAPI.listChannels();
      setChannels(data);
    } catch (err) {
      console.error('Error loading channels:', err);
    }
  };

  const loadPosts = useCallback(async (append = false) => {
    setPostsLoading(true);
    setError(null);
    try {
      const offset = append ? postsOffset : 0;
      const data = await trendsAPI.listPosts({
        topic: selectedTopic || null,
        channelId: selectedChannel || null,
        offset,
        limit: 30,
      });
      if (append) {
        setPosts(prev => [...prev, ...data.posts]);
      } else {
        setPosts(data.posts);
      }
      setPostsTotal(data.total);
      setPostsOffset(offset + data.posts.length);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load posts');
    } finally {
      setPostsLoading(false);
    }
  }, [selectedTopic, selectedChannel, postsOffset]);

  // Reload posts when filters change
  useEffect(() => {
    setPostsOffset(0);
    loadPosts(false);
  }, [selectedTopic, selectedChannel]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      const result = await trendsAPI.refresh();
      setSuccess(`Обновлено: ${result.new_posts} новых постов из ${result.channels_checked} каналов`);
      loadPosts(false);
      loadStatus();
    } catch (err) {
      setError(err.response?.data?.detail || 'Refresh failed');
    } finally {
      setRefreshing(false);
    }
  };

  const handleAddTopic = async (e) => {
    e.preventDefault();
    if (!newTopic.trim()) return;
    setAddingTopic(true);
    try {
      await trendsAPI.addTopic(newTopic.trim());
      setNewTopic('');
      loadTopics();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to add topic');
    } finally {
      setAddingTopic(false);
    }
  };

  const handleDeleteTopic = async (topicId) => {
    try {
      await trendsAPI.deleteTopic(topicId);
      setTopics(prev => prev.filter(t => t.id !== topicId));
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete topic');
    }
  };

  const handleAddChannel = async (e) => {
    e.preventDefault();
    if (!newChannel.trim()) return;
    setAddingChannel(true);
    try {
      await trendsAPI.addChannel(newChannel.trim());
      setNewChannel('');
      loadChannels();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to add channel');
    } finally {
      setAddingChannel(false);
    }
  };

  const handleDeleteChannel = async (channelId) => {
    try {
      await trendsAPI.deleteChannel(channelId);
      setChannels(prev => prev.filter(c => c.id !== channelId));
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete channel');
    }
  };

  const handleClearAllPosts = async () => {
    if (!window.confirm('Удалить все посты и сбросить каналы? Это действие нельзя отменить.')) return;
    try {
      const result = await trendsAPI.clearAllPosts();
      setPosts([]);
      setPostsTotal(0);
      setPostsOffset(0);
      setSuccess(`Удалено ${result.deleted_count} постов`);
      loadStatus();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to clear posts');
    }
  };

  const handleDeletePost = async (postId) => {
    try {
      await trendsAPI.deletePost(postId);
      setPosts(prev => prev.filter(p => p.id !== postId));
      setPostsTotal(prev => prev - 1);
      setSelectedPost(null);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to delete post');
    }
  };

  const getMediaSrc = (url) => {
    if (!url) return null;
    const token = authAPI.getToken();
    const separator = url.includes('?') ? '&' : '?';
    if (url.startsWith('http')) return `${url}${separator}token=${token}`;
    return `${API_BASE_URL}${url}${separator}token=${token}`;
  };

  const formatDate = (dateStr) => {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    return d.toLocaleDateString('ru-RU', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  const formatViews = (views) => {
    if (!views) return '0';
    if (views >= 1000000) return (views / 1000000).toFixed(1) + 'M';
    if (views >= 1000) return (views / 1000).toFixed(1) + 'K';
    return views.toString();
  };

  return (
    <div className="trend-search">
      <div className="trend-search-header">
        <h1>Поиск трендов</h1>
        <div className="trend-search-header-actions">
          {status && (
            <div className="trend-status-bar">
              <div className={`trend-status-dot ${status.running ? '' : 'inactive'}`}></div>
              <span>{status.channels_count} каналов, {status.posts_count} постов</span>
            </div>
          )}
        </div>
      </div>

      {error && <div className="trend-error">{error}</div>}
      {success && <div className="trend-success">{success}</div>}

      <div className="trend-tabs">
        <button
          className={`trend-tab ${activeTab === 'posts' ? 'active' : ''}`}
          onClick={() => setActiveTab('posts')}
        >
          Посты
        </button>
        <button
          className={`trend-tab ${activeTab === 'topics' ? 'active' : ''}`}
          onClick={() => setActiveTab('topics')}
        >
          Темы ({topics.length})
        </button>
        <button
          className={`trend-tab ${activeTab === 'channels' ? 'active' : ''}`}
          onClick={() => setActiveTab('channels')}
        >
          Каналы ({channels.length})
        </button>
      </div>

      {/* Posts Tab */}
      {activeTab === 'posts' && (
        <>
          <div className="trend-filters">
            <select
              className="trend-filter-select"
              value={selectedTopic}
              onChange={(e) => setSelectedTopic(e.target.value)}
            >
              <option value="">Все темы</option>
              {topics.map(t => (
                <option key={t.id} value={t.keyword}>{t.keyword}</option>
              ))}
            </select>
            <select
              className="trend-filter-select"
              value={selectedChannel}
              onChange={(e) => setSelectedChannel(e.target.value)}
            >
              <option value="">Все каналы</option>
              {channels.map(ch => (
                <option key={ch.id} value={ch.id}>
                  {ch.title || `@${ch.channel}`}
                </option>
              ))}
            </select>
            <button
              className="trend-refresh-btn"
              onClick={handleRefresh}
              disabled={refreshing}
            >
              {refreshing ? 'Обновление...' : 'Обновить'}
            </button>
            {postsTotal > 0 && (
              <button
                className="trend-clear-btn"
                onClick={handleClearAllPosts}
              >
                Очистить всё
              </button>
            )}
          </div>

          {postsLoading && posts.length === 0 ? (
            <div className="trend-loading">Загрузка постов...</div>
          ) : posts.length === 0 ? (
            <div className="trend-empty">
              Постов пока нет. Добавьте каналы и нажмите "Обновить".
            </div>
          ) : (
            <>
              <div className="trend-posts-grid">
                {posts.map(post => (
                  <div
                    key={post.id}
                    className="trend-post-card"
                    onClick={() => setSelectedPost(post)}
                  >
                    {post.media_urls && post.media_urls.length > 0 && (
                      <img
                        className="trend-post-card-image"
                        src={getMediaSrc(post.media_urls[0])}
                        alt=""
                        loading="lazy"
                        onError={(e) => { e.target.style.display = 'none'; }}
                      />
                    )}
                    <div className="trend-post-card-body">
                      <div className="trend-post-channel">
                        <div className="trend-post-channel-icon">
                          {(post.channel_title || post.channel_username || '?')[0].toUpperCase()}
                        </div>
                        <span className="trend-post-channel-name">
                          @{post.channel_username}
                          {post.channel_title && ` — ${post.channel_title}`}
                        </span>
                      </div>
                      <div className="trend-post-text">
                        {post.text_preview || post.text || ''}
                      </div>
                      <div className="trend-post-footer">
                        <span>{formatDate(post.date)}</span>
                        <span>{formatViews(post.views)} views</span>
                        {post.reactions && post.reactions.length > 0 && (
                          <div className="trend-post-reactions">
                            {post.reactions.slice(0, 5).map((r, i) => (
                              <span key={i} className="trend-post-reaction">
                                {r.emoji} {r.count}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {posts.length < postsTotal && (
                <div className="trend-load-more">
                  <button
                    className="trend-load-more-btn"
                    onClick={() => loadPosts(true)}
                    disabled={postsLoading}
                  >
                    {postsLoading ? 'Загрузка...' : 'Загрузить ещё'}
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}

      {/* Topics Tab */}
      {activeTab === 'topics' && (
        <div className="trend-topics-section">
          <form className="trend-add-form" onSubmit={handleAddTopic}>
            <input
              className="trend-add-input"
              type="text"
              placeholder="Введите ключевое слово..."
              value={newTopic}
              onChange={(e) => setNewTopic(e.target.value)}
            />
            <button className="trend-add-btn" type="submit" disabled={addingTopic || !newTopic.trim()}>
              {addingTopic ? '...' : 'Добавить'}
            </button>
          </form>
          {topics.length === 0 ? (
            <div className="trend-empty">Темы не добавлены</div>
          ) : (
            <div className="trend-chips">
              {topics.map(t => (
                <div key={t.id} className="trend-chip">
                  {t.keyword}
                  <button className="trend-chip-delete" onClick={() => handleDeleteTopic(t.id)}>
                    &times;
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Channels Tab */}
      {activeTab === 'channels' && (
        <div className="trend-channels-section">
          <form className="trend-add-form" onSubmit={handleAddChannel}>
            <input
              className="trend-add-input"
              type="text"
              placeholder="@username или https://t.me/channel"
              value={newChannel}
              onChange={(e) => setNewChannel(e.target.value)}
            />
            <button className="trend-add-btn" type="submit" disabled={addingChannel || !newChannel.trim()}>
              {addingChannel ? '...' : 'Добавить'}
            </button>
          </form>
          {channels.length === 0 ? (
            <div className="trend-empty">Каналы не добавлены</div>
          ) : (
            <table className="trend-channels-table">
              <thead>
                <tr>
                  <th>Канал</th>
                  <th>Название</th>
                  <th>Последняя проверка</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {channels.map(ch => (
                  <tr key={ch.id}>
                    <td>@{ch.channel}</td>
                    <td>{ch.title || '—'}</td>
                    <td>{ch.last_checked_at ? formatDate(ch.last_checked_at) : 'Не проверялся'}</td>
                    <td>
                      <button
                        className="trend-channel-delete-btn"
                        onClick={() => handleDeleteChannel(ch.id)}
                      >
                        Удалить
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Post Detail Modal */}
      {selectedPost && (
        <div className="trend-modal-overlay" onClick={() => setSelectedPost(null)}>
          <div className="trend-modal" onClick={(e) => e.stopPropagation()}>
            <div className="trend-modal-header">
              <h3>@{selectedPost.channel_username}{selectedPost.channel_title && ` — ${selectedPost.channel_title}`}</h3>
              <button className="trend-modal-close" onClick={() => setSelectedPost(null)}>&times;</button>
            </div>
            <div className="trend-modal-body">
              {selectedPost.media_urls && selectedPost.media_urls.map((url, i) => (
                <img
                  key={i}
                  className="trend-modal-image"
                  src={getMediaSrc(url)}
                  alt=""
                  onError={(e) => { e.target.style.display = 'none'; }}
                />
              ))}
              <div className="trend-modal-text">{selectedPost.text || ''}</div>
              <div className="trend-modal-meta">
                <span>{formatDate(selectedPost.date)}</span>
                <span>{formatViews(selectedPost.views)} views</span>
                {selectedPost.reactions && selectedPost.reactions.length > 0 && (
                  <div className="trend-post-reactions">
                    {selectedPost.reactions.map((r, i) => (
                      <span key={i} className="trend-post-reaction">{r.emoji} {r.count}</span>
                    ))}
                  </div>
                )}
                <a
                  className="trend-modal-link"
                  href={`https://t.me/${selectedPost.channel_username}/${selectedPost.telegram_message_id}`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Открыть в Telegram
                </a>
                <button
                  className="trend-channel-delete-btn"
                  onClick={() => handleDeletePost(selectedPost.id)}
                  style={{ marginLeft: 'auto' }}
                >
                  Удалить пост
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default TrendSearch;
