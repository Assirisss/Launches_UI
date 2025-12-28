import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import ContentPlanBlocks from './ContentPlanBlocks';
import ContentPlanCalendar from './ContentPlanCalendar';
import DatePicker from './DatePicker';
import './ContentPlan.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function ContentPlan() {
  const [viewMode, setViewMode] = useState('blocks'); // 'blocks' or 'calendar'
  const [posts, setPosts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showAddModal, setShowAddModal] = useState(false);
  const [editingPost, setEditingPost] = useState(null);
  
  // Ref to track loading state and prevent race conditions
  const isLoadingRef = useRef(false);
  const loadPostsAbortControllerRef = useRef(null);

  // Get today's date in YYYY-MM-DD format
  const getTodayDate = () => {
    const today = new Date();
    const year = today.getFullYear();
    const month = String(today.getMonth() + 1).padStart(2, '0');
    const day = String(today.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
  };

  // Form state for add/edit
  const [formData, setFormData] = useState({
    title: '',
    text: '',
    publish_date: getTodayDate(),
    parent_post_id: ''
  });

  // Load posts on mount
  useEffect(() => {
    console.log('ContentPlan mounted, loading posts...');
    loadPosts();
    
    // Cleanup: cancel any pending requests when component unmounts
    return () => {
      console.log('ContentPlan unmounting, cancelling requests...');
      if (loadPostsAbortControllerRef.current) {
        loadPostsAbortControllerRef.current.abort();
        loadPostsAbortControllerRef.current = null;
      }
      isLoadingRef.current = false;
    };
  }, []);

  const loadPosts = async () => {
    // Prevent multiple simultaneous calls
    if (isLoadingRef.current) {
      console.log('loadPosts already in progress, skipping...');
      return;
    }

    // Cancel any previous request
    if (loadPostsAbortControllerRef.current) {
      console.log('Cancelling previous request...');
      loadPostsAbortControllerRef.current.abort();
      loadPostsAbortControllerRef.current = null;
    }

    // Create new AbortController for this request
    const abortController = new AbortController();
    loadPostsAbortControllerRef.current = abortController;
    isLoadingRef.current = true;

    console.log('Starting loadPosts...');
    setLoading(true);
    setError(null);
    
    try {
      // Always load all posts (no expert filtering)
      const url = `${API_BASE_URL}/api/v1/content-plan/posts`;
      console.log('Making request to:', url);

      const response = await axios.get(url, { signal: abortController.signal });
      console.log('Response received, status:', response.status);
      
      // Check if request was aborted before processing
      if (abortController.signal.aborted) {
        console.log('loadPosts request was aborted after response');
        isLoadingRef.current = false;
        return;
      }
      
      const postsData = response.data || [];
      console.log(`Loaded ${postsData.length} posts from database`);
      setPosts(postsData);
      setLoading(false);
      isLoadingRef.current = false;
      console.log('loadPosts completed successfully');
      
    } catch (err) {
      // Check if request was aborted
      if (axios.isCancel(err) || err.name === 'AbortError' || abortController.signal.aborted) {
        console.log('loadPosts request was cancelled');
        isLoadingRef.current = false;
        return;
      }
      
      console.error('Error loading posts:', err);
      const errorDetail = err.response?.data?.detail;
      const errorMessage = typeof errorDetail === 'string'
        ? errorDetail
        : (Array.isArray(errorDetail)
          ? errorDetail.map(e => e.msg || JSON.stringify(e)).join(', ')
          : (errorDetail?.msg || JSON.stringify(errorDetail) || err.message || 'Ошибка загрузки постов'));
      setError(errorMessage);
      setPosts([]);
      setLoading(false);
      isLoadingRef.current = false;
      console.log('loadPosts completed with error');
    } finally {
      // Cleanup
      if (loadPostsAbortControllerRef.current === abortController) {
        loadPostsAbortControllerRef.current = null;
      }
      console.log('loadPosts finally block executed');
    }
  };

  const handleAddPost = async () => {
    if (!formData.title.trim() || !formData.text.trim() || !formData.publish_date) {
      setError('Заполните все поля');
      return;
    }

    try {
      const postData = {
        title: formData.title,
        text: formData.text,
        publish_date: formData.publish_date
      };
      if (formData.parent_post_id) {
        postData.parent_post_id = formData.parent_post_id;
      }

      await axios.post(`${API_BASE_URL}/api/v1/content-plan/posts`, postData);

      setShowAddModal(false);
      setFormData({ title: '', text: '', publish_date: getTodayDate(), parent_post_id: '' });
      
      // Small delay to ensure server has processed the change
      await new Promise(resolve => setTimeout(resolve, 100));
      await loadPosts();
    } catch (err) {
      console.error('Error adding post:', err);
      const errorDetail = err.response?.data?.detail;
      const errorMessage = typeof errorDetail === 'string'
        ? errorDetail
        : (Array.isArray(errorDetail)
          ? errorDetail.map(e => e.msg || JSON.stringify(e)).join(', ')
          : (errorDetail?.msg || JSON.stringify(errorDetail) || err.message || 'Ошибка создания поста'));
      setError(errorMessage);
    }
  };

  const handleUpdatePost = async (postId, updateData = null) => {
    // If updateData is provided, use it (for direct updates from layout)
    if (updateData) {
      try {
        // Always include parent_post_id, even if null
        const postData = {
          ...updateData,
          parent_post_id: updateData.parent_post_id !== undefined ? updateData.parent_post_id : null
        };
        await axios.put(`${API_BASE_URL}/api/v1/content-plan/posts/${postId}`, postData);
        
        // Small delay to ensure server has processed the change
        await new Promise(resolve => setTimeout(resolve, 100));
        await loadPosts();
        return;
      } catch (err) {
        console.error('Error updating post:', err);
        const errorDetail = err.response?.data?.detail;
        const errorMessage = typeof errorDetail === 'string'
          ? errorDetail
          : (Array.isArray(errorDetail)
            ? errorDetail.map(e => e.msg || JSON.stringify(e)).join(', ')
            : (errorDetail?.msg || JSON.stringify(errorDetail) || err.message || 'Ошибка обновления поста'));
        setError(errorMessage);
        return;
      }
    }

    // Otherwise, use form data (for modal updates)
    if (!formData.title.trim() || !formData.text.trim() || !formData.publish_date) {
      setError('Заполните все поля');
      return;
    }

    try {
      const postData = {
        title: formData.title,
        text: formData.text,
        publish_date: formData.publish_date,
        parent_post_id: formData.parent_post_id || null // Explicitly send null if empty
      };

      await axios.put(`${API_BASE_URL}/api/v1/content-plan/posts/${postId}`, postData);

      setEditingPost(null);
      setFormData({ title: '', text: '', publish_date: getTodayDate(), parent_post_id: '' });
      
      // Small delay to ensure server has processed the change
      await new Promise(resolve => setTimeout(resolve, 100));
      await loadPosts();
    } catch (err) {
      console.error('Error updating post:', err);
      const errorDetail = err.response?.data?.detail;
      const errorMessage = typeof errorDetail === 'string'
        ? errorDetail
        : (Array.isArray(errorDetail)
          ? errorDetail.map(e => e.msg || JSON.stringify(e)).join(', ')
          : (errorDetail?.msg || JSON.stringify(errorDetail) || err.message || 'Ошибка обновления поста'));
      setError(errorMessage);
    }
  };

  const handleDeletePost = async (postId) => {
    if (!window.confirm('Вы уверены, что хотите удалить этот пост?')) {
      return;
    }

    try {
      await axios.delete(`${API_BASE_URL}/api/v1/content-plan/posts/${postId}`);
      
      // Small delay to ensure server has processed the change
      await new Promise(resolve => setTimeout(resolve, 100));
      await loadPosts();
    } catch (err) {
      console.error('Error deleting post:', err);
      const errorDetail = err.response?.data?.detail;
      const errorMessage = typeof errorDetail === 'string'
        ? errorDetail
        : (Array.isArray(errorDetail)
          ? errorDetail.map(e => e.msg || JSON.stringify(e)).join(', ')
          : (errorDetail?.msg || JSON.stringify(errorDetail) || err.message || 'Ошибка удаления поста'));
      setError(errorMessage);
    }
  };

  const openEditModal = (post) => {
    setEditingPost(post);
    setFormData({
      title: post.title,
      text: post.text,
      publish_date: post.publish_date,
      parent_post_id: post.parent_post_id || ''
    });
    setShowAddModal(true);
  };

  const openCreateModalWithDate = (date) => {
    setEditingPost(null);
    setFormData({ title: '', text: '', publish_date: date, parent_post_id: '' });
    setShowAddModal(true);
  };

  const closeModal = () => {
    setShowAddModal(false);
    setEditingPost(null);
    setFormData({ title: '', text: '', publish_date: getTodayDate(), parent_post_id: '' });
  };

  return (
    <div className="content-plan-container">
      <div className="content-plan-header">
        <div>
          <h2>📅 Контент план</h2>
          {viewMode === 'blocks' && (
            <p className="content-plan-hint">
              💡 Перетащите от одного поста к другому, чтобы создать связь "продолжение"
            </p>
          )}
        </div>
        <div className="content-plan-controls">
          <div style={{ fontSize: '12px', color: '#666', marginBottom: '10px' }}>
            Всего постов: {posts.length}
          </div>
          <div className="view-mode-toggle">
            <button
              className={viewMode === 'blocks' ? 'active' : ''}
              onClick={() => setViewMode('blocks')}
            >
              Блоки
            </button>
            <button
              className={viewMode === 'calendar' ? 'active' : ''}
              onClick={() => setViewMode('calendar')}
            >
              Календарь
            </button>
          </div>
          <button className="add-post-btn" onClick={() => setShowAddModal(true)}>
            + Добавить пост
          </button>
        </div>
      </div>

      {error && (
        <div className="content-plan-error">
          <p>{typeof error === 'string' ? error : JSON.stringify(error)}</p>
          <button onClick={() => setError(null)}>✕</button>
        </div>
      )}

      {loading ? (
        <div className="content-plan-loading">
          <p>Загрузка...</p>
        </div>
      ) : (
        <>
          {viewMode === 'blocks' ? (
            <ContentPlanBlocks
              posts={posts}
              onEdit={openEditModal}
              onDelete={handleDeletePost}
              onUpdatePost={handleUpdatePost}
            />
          ) : (
            <ContentPlanCalendar
              posts={posts}
              onEdit={openEditModal}
              onDelete={handleDeletePost}
              onUpdatePost={handleUpdatePost}
              onCreatePost={openCreateModalWithDate}
            />
          )}
        </>
      )}

      {showAddModal && (
        <div className="content-plan-modal-overlay" onClick={closeModal}>
          <div className="content-plan-modal" onClick={(e) => e.stopPropagation()}>
            <div className="content-plan-modal-header">
              <h3>{editingPost ? 'Редактировать пост' : 'Добавить пост'}</h3>
              <button className="close-btn" onClick={closeModal}>✕</button>
            </div>
            <div className="content-plan-modal-body">
              <div className="form-group">
                <label>Название</label>
                <input
                  type="text"
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                  placeholder="Введите название поста"
                />
              </div>
              <div className="form-group">
                <label>Текст</label>
                <textarea
                  value={formData.text}
                  onChange={(e) => setFormData({ ...formData, text: e.target.value })}
                  placeholder="Введите текст поста"
                  rows="6"
                />
              </div>
              <div className="form-group">
                <label>Дата размещения</label>
                <DatePicker
                  value={formData.publish_date}
                  onChange={(e) => setFormData({ ...formData, publish_date: e.target.value })}
                />
              </div>
            </div>
            <div className="content-plan-modal-footer">
              <button className="cancel-btn" onClick={closeModal}>Отмена</button>
              <button
                className="save-btn"
                onClick={() => editingPost ? handleUpdatePost(editingPost.id) : handleAddPost()}
              >
                {editingPost ? 'Сохранить' : 'Добавить'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ContentPlan;

