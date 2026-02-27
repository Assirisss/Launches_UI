import React, { useState, useEffect, useRef, useMemo } from 'react';
import { contentPlanAPI } from '../api/contentPlanAPI';
import ContentPlanCalendar from './ContentPlanCalendar';
import ContentPlanWeekView from './ContentPlanWeekView';
import ContentPlanSidePanel from './ContentPlanSidePanel';
import './ContentPlan2.css';

function ContentPlan2() {
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [viewMode, setViewMode] = useState('month');

  // Side panel state
  const [panelMode, setPanelMode] = useState(null); // null | 'create' | 'edit'
  const [panelPost, setPanelPost] = useState(null);

  const isLoadingRef = useRef(false);

  const getTodayDate = () => {
    const today = new Date();
    const year = today.getFullYear();
    const month = String(today.getMonth() + 1).padStart(2, '0');
    const day = String(today.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  };

  const [formData, setFormData] = useState({
    title: '',
    text: '',
    publish_date: getTodayDate(),
    parent_post_id: ''
  });

  // Stats
  const stats = useMemo(() => {
    const now = new Date();
    const todayStr = getTodayDate();

    // Start of current week (Monday)
    const dayOfWeek = now.getDay();
    const mondayOffset = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
    const weekStart = new Date(now);
    weekStart.setDate(now.getDate() + mondayOffset);
    const weekStartStr = `${weekStart.getFullYear()}-${String(weekStart.getMonth() + 1).padStart(2, '0')}-${String(weekStart.getDate()).padStart(2, '0')}`;

    const weekEnd = new Date(weekStart);
    weekEnd.setDate(weekStart.getDate() + 6);
    const weekEndStr = `${weekEnd.getFullYear()}-${String(weekEnd.getMonth() + 1).padStart(2, '0')}-${String(weekEnd.getDate()).padStart(2, '0')}`;

    let thisWeek = 0;
    let upcoming = 0;
    let past = 0;

    posts.forEach((p) => {
      const d = p.publish_date;
      if (d >= weekStartStr && d <= weekEndStr) thisWeek++;
      if (d > todayStr) upcoming++;
      if (d < todayStr) past++;
    });

    return { total: posts.length, thisWeek, upcoming, past };
  }, [posts]);

  // Load posts
  useEffect(() => {
    loadPosts();
  }, []);

  const loadPosts = async () => {
    if (isLoadingRef.current) return;
    isLoadingRef.current = true;
    setLoading(true);
    setError(null);

    try {
      const data = await contentPlanAPI.getPosts();
      setPosts(data || []);
    } catch (err) {
      const detail = err.response?.data?.detail;
      const msg = typeof detail === 'string'
        ? detail
        : (Array.isArray(detail)
          ? detail.map((e) => e.msg || JSON.stringify(e)).join(', ')
          : err.message || 'Ошибка загрузки постов');
      setError(msg);
      setPosts([]);
    } finally {
      setLoading(false);
      isLoadingRef.current = false;
    }
  };

  // CRUD
  const handleAddPost = async () => {
    if (!formData.title.trim() || !formData.text.trim() || !formData.publish_date) {
      setError('Заполните все поля');
      return;
    }
    try {
      const postData = { title: formData.title, text: formData.text, publish_date: formData.publish_date };
      if (formData.parent_post_id) postData.parent_post_id = formData.parent_post_id;
      await contentPlanAPI.createPost(postData);
      closeSidePanel();
      await loadPosts();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : err.message || 'Ошибка создания поста');
    }
  };

  const handleUpdatePost = async (postId, updateData = null) => {
    if (updateData) {
      // Direct update (drag-and-drop)
      try {
        await contentPlanAPI.updatePost(postId, {
          ...updateData,
          parent_post_id: updateData.parent_post_id !== undefined ? updateData.parent_post_id : null,
        });
        await loadPosts();
      } catch (err) {
        const detail = err.response?.data?.detail;
        setError(typeof detail === 'string' ? detail : err.message || 'Ошибка обновления поста');
      }
      return;
    }

    // Form-based update (side panel)
    if (!formData.title.trim() || !formData.text.trim() || !formData.publish_date) {
      setError('Заполните все поля');
      return;
    }
    try {
      await contentPlanAPI.updatePost(postId, {
        title: formData.title,
        text: formData.text,
        publish_date: formData.publish_date,
        parent_post_id: formData.parent_post_id || null,
      });
      closeSidePanel();
      await loadPosts();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : err.message || 'Ошибка обновления поста');
    }
  };

  const handleDeletePost = async (postId) => {
    try {
      await contentPlanAPI.deletePost(postId);
      closeSidePanel();
      await loadPosts();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : err.message || 'Ошибка удаления поста');
    }
  };

  // Side panel actions
  const openEditPanel = (post) => {
    setPanelPost(post);
    setPanelMode('edit');
    setFormData({
      title: post.title,
      text: post.text,
      publish_date: post.publish_date,
      parent_post_id: post.parent_post_id || '',
    });
  };

  const openCreatePanel = (date) => {
    setPanelPost(null);
    setPanelMode('create');
    setFormData({ title: '', text: '', publish_date: date || getTodayDate(), parent_post_id: '' });
  };

  const closeSidePanel = () => {
    setPanelMode(null);
    setPanelPost(null);
    setFormData({ title: '', text: '', publish_date: getTodayDate(), parent_post_id: '' });
  };

  const handlePanelSave = () => {
    if (panelMode === 'edit' && panelPost) {
      handleUpdatePost(panelPost.id);
    } else {
      handleAddPost();
    }
  };

  const handlePanelDelete = () => {
    if (panelPost) handleDeletePost(panelPost.id);
  };

  return (
    <div className="cp2-container">
      {/* Header */}
      <div className="cp2-header">
        <h1>Контент-план</h1>
        <div className="cp2-header-right">
          <div className="cp2-view-toggle">
            <button
              className={viewMode === 'month' ? 'active' : ''}
              onClick={() => setViewMode('month')}
            >
              Месяц
            </button>
            <button
              className={viewMode === 'week' ? 'active' : ''}
              onClick={() => setViewMode('week')}
            >
              Неделя
            </button>
          </div>
          <button className="cp2-add-btn" onClick={() => openCreatePanel()}>
            + Новый пост
          </button>
        </div>
      </div>

      {/* Stats */}
      <div className="cp2-stats">
        <div className="cp2-stat-card">
          <div className="cp2-stat-value">{stats.total}</div>
          <div className="cp2-stat-label">Всего постов</div>
        </div>
        <div className="cp2-stat-card accent">
          <div className="cp2-stat-value">{stats.thisWeek}</div>
          <div className="cp2-stat-label">На этой неделе</div>
        </div>
        <div className="cp2-stat-card">
          <div className="cp2-stat-value">{stats.upcoming}</div>
          <div className="cp2-stat-label">Предстоящие</div>
        </div>
        <div className="cp2-stat-card">
          <div className="cp2-stat-value">{stats.past}</div>
          <div className="cp2-stat-label">Опубликованные</div>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="cp2-error">
          <p>{typeof error === 'string' ? error : JSON.stringify(error)}</p>
          <button onClick={() => setError(null)}>✕</button>
        </div>
      )}

      {/* Calendar area */}
      {loading ? (
        <div className="cp2-loading">Загрузка...</div>
      ) : (
        <div className="cp2-calendar-area">
          {viewMode === 'month' ? (
            <ContentPlanCalendar
              posts={posts}
              onEdit={openEditPanel}
              onDelete={handleDeletePost}
              onUpdatePost={handleUpdatePost}
              onCreatePost={openCreatePanel}
            />
          ) : (
            <ContentPlanWeekView
              posts={posts}
              onEdit={openEditPanel}
              onDelete={handleDeletePost}
              onUpdatePost={handleUpdatePost}
              onCreatePost={openCreatePanel}
            />
          )}
        </div>
      )}

      {/* Side Panel */}
      {panelMode && (
        <ContentPlanSidePanel
          mode={panelMode}
          formData={formData}
          setFormData={setFormData}
          onSave={handlePanelSave}
          onDelete={handlePanelDelete}
          onClose={closeSidePanel}
        />
      )}
    </div>
  );
}

export default ContentPlan2;
