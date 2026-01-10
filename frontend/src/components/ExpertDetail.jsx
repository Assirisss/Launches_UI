import React, { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import TelegramPreview from './TelegramPreview';
import OfferSettings from './OfferSettings';
import { telegramAPI } from '../api/telegram';
import './ExpertDetail.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

// Editable Field Component
function EditableField({ 
  label, 
  value, 
  fieldName, 
  onSave, 
  type = 'text',
  placeholder = '',
  options = null,
  className = '',
  dataAttribute = null
}) {
  const [isEditing, setIsEditing] = useState(false);
  const [editValue, setEditValue] = useState(value || '');
  const [isSaving, setIsSaving] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    // Update editValue when value prop changes (after save)
    setEditValue(value || '');
  }, [value]);

  useEffect(() => {
    if (isEditing && inputRef.current) {
      if (type === 'textarea') {
        inputRef.current.focus();
        inputRef.current.select();
      } else if (type === 'select') {
        // For select, immediately focus to prepare for dropdown
        // The dropdown will open on the next click or automatically in some browsers
        requestAnimationFrame(() => {
          if (inputRef.current) {
            inputRef.current.focus();
          }
        });
      } else {
        inputRef.current.focus();
      }
    }
  }, [isEditing, type]);

  const handleClick = (e) => {
    if (!isEditing) {
      setIsEditing(true);
      // For select type, prevent default to avoid double-click issue
      if (type === 'select') {
        e.preventDefault();
        e.stopPropagation();
      }
    }
  };

  const handleSave = async (newValue = null) => {
    const valueToSave = newValue !== null ? newValue : editValue;
    if (valueToSave !== (value || '')) {
      setIsSaving(true);
      try {
        await onSave(fieldName, valueToSave || null);
      } catch (err) {
        console.error('Error saving field:', err);
        setEditValue(value || '');
      } finally {
        setIsSaving(false);
      }
    }
    setIsEditing(false);
  };

  const handleCancel = () => {
    setEditValue(value || '');
    setIsEditing(false);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && type !== 'textarea') {
      e.preventDefault();
      handleSave();
    } else if (e.key === 'Escape') {
      handleCancel();
    }
  };

  const handleBlur = (e) => {
    // Save automatically on blur
    setTimeout(() => {
      if (!isSaving && isEditing) {
        handleSave();
      }
    }, 200);
  };

  const displayValue = value || placeholder || 'Нажмите для редактирования';

  if (isEditing) {
    if (type === 'textarea') {
      return (
        <div className={`expert-detail-info-item ${className}`}>
          <label>{label}</label>
          <div className="expert-detail-editing-wrapper">
            <textarea
              ref={inputRef}
              className="expert-detail-info-value expert-detail-editable"
              value={editValue}
              onChange={(e) => setEditValue(e.target.value)}
              onKeyDown={handleKeyDown}
              onBlur={handleBlur}
              placeholder={placeholder}
              rows={4}
            />
            {isSaving && (
              <span style={{ marginLeft: '8px', color: '#666', fontSize: '12px' }}>Сохранение...</span>
            )}
          </div>
        </div>
      );
    } else if (type === 'select') {
      const handleSelectChange = async (e) => {
        const newValue = e.target.value;
        const valueToSave = newValue === '' ? null : newValue;
        const currentValue = value || '';
        
        // Save immediately with new value
        if (newValue !== currentValue) {
          setIsSaving(true);
          try {
            console.log('Saving priority:', fieldName, 'old:', currentValue, 'new:', valueToSave);
            await onSave(fieldName, valueToSave);
            // Don't update editValue here - it will be updated via useEffect when value prop changes
          } catch (err) {
            console.error('Error saving field:', err);
            // Revert to original value on error
            setEditValue(value || '');
            alert(err.message || 'Ошибка сохранения приоритета');
          } finally {
            setIsSaving(false);
            // Close editing after a short delay to allow state update
            setTimeout(() => {
              setIsEditing(false);
            }, 100);
          }
        } else {
          // No change, just close editing
          setIsEditing(false);
        }
      };

      // Get priority class and data attribute for select to maintain styling
      const getPriorityDataAttr = () => {
        if (!editValue) return null;
        if (editValue === 'Низкий') return { 'data-priority': 'low' };
        if (editValue === 'Средний') return { 'data-priority': 'medium' };
        if (editValue === 'Высокий') return { 'data-priority': 'high' };
        return null;
      };
      
      const priorityDataAttr = getPriorityDataAttr();
      const priorityClass = priorityDataAttr 
        ? `expert-detail-priority expert-detail-editable`
        : 'expert-detail-info-value expert-detail-editable';
      
      return (
        <div className={`expert-detail-info-item ${className}`}>
          <label>{label}</label>
          <div className="expert-detail-editing-wrapper">
            <select
              ref={inputRef}
              className={priorityClass}
              value={editValue}
              onChange={handleSelectChange}
              disabled={isSaving}
              {...priorityDataAttr}
            >
              <option value="">Не выбран</option>
              {options.map(opt => (
                <option key={opt} value={opt}>{opt}</option>
              ))}
            </select>
            {isSaving && (
              <span style={{ marginLeft: '8px', color: '#666' }}>Сохранение...</span>
            )}
          </div>
        </div>
      );
    } else {
      return (
        <div className={`expert-detail-info-item ${className}`}>
          <label>{label}</label>
          <div className="expert-detail-editing-wrapper">
            <input
              ref={inputRef}
              type={type}
              className="expert-detail-info-value expert-detail-editable"
              value={editValue}
              onChange={(e) => setEditValue(e.target.value)}
              onKeyDown={handleKeyDown}
              onBlur={handleBlur}
              placeholder={placeholder}
            />
            {isSaving && (
              <span style={{ marginLeft: '8px', color: '#666', fontSize: '12px' }}>Сохранение...</span>
            )}
          </div>
        </div>
      );
    }
  }

  // Display mode
  const displayClassName = type === 'select' && value 
    ? `expert-detail-info-value expert-detail-clickable expert-detail-priority ${!value ? 'expert-detail-empty' : ''}`
    : `expert-detail-info-value expert-detail-clickable ${!value ? 'expert-detail-empty' : ''}`;

  // For telegram and youtube, show as link if it's a URL
  const renderDisplayValue = () => {
    if (!value) {
      return <span className="expert-detail-placeholder-text">{placeholder || 'Нажмите для редактирования'}</span>;
    }
    
    if (fieldName === 'telegram' && value) {
      const telegramUrl = value.startsWith('http') ? value : `https://t.me/${value.replace('@', '')}`;
      return (
        <a 
          href={telegramUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="expert-detail-link"
          onClick={(e) => e.stopPropagation()}
        >
          {value}
        </a>
      );
    }
    
    if (fieldName === 'youtube' && value) {
      return (
        <a 
          href={value}
          target="_blank"
          rel="noopener noreferrer"
          className="expert-detail-link"
          onClick={(e) => e.stopPropagation()}
        >
          {value}
        </a>
      );
    }
    
    return value;
  };

  // Special handling for select to open immediately
  const handleSelectClick = (e) => {
    if (!isEditing) {
      e.preventDefault();
      setIsEditing(true);
      // Immediately focus the select after state update
      setTimeout(() => {
        if (inputRef.current) {
          inputRef.current.focus();
          // Try to open dropdown by dispatching mousedown
          const mouseEvent = new MouseEvent('mousedown', {
            bubbles: true,
            cancelable: true,
            view: window
          });
          inputRef.current.dispatchEvent(mouseEvent);
        }
      }, 0);
    }
  };

  return (
    <div className={`expert-detail-info-item ${className}`}>
      <label>{label}</label>
      <div 
        className={displayClassName}
        onClick={type === 'select' ? handleSelectClick : handleClick}
        {...(dataAttribute ? { [dataAttribute.name]: dataAttribute.value } : {})}
      >
        {renderDisplayValue()}
      </div>
    </div>
  );
}

// Вспомогательная функция для экранирования HTML
const escapeHtml = (text) => {
  if (!text) return '';
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
};

function ExpertDetail() {
  const { expertId } = useParams();
  const navigate = useNavigate();
  const [expert, setExpert] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [parsing, setParsing] = useState(false);
  const [parseMessage, setParseMessage] = useState(null);
  const [viewingPosts, setViewingPosts] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [analyzingExpert, setAnalyzingExpert] = useState(false);
  const [expertAnalysis, setExpertAnalysis] = useState(null);
  const [offerText, setOfferText] = useState('');
  const [offerMode, setOfferMode] = useState('manual'); // 'manual' or 'ai'
  const [offerTopic, setOfferTopic] = useState('');
  const [generatingOffer, setGeneratingOffer] = useState(false);
  const [offerSettingsOpen, setOfferSettingsOpen] = useState(false);
  const [offerSettings, setOfferSettings] = useState(null);
  const [analysisDate, setAnalysisDate] = useState(null);
  const [offerDate, setOfferDate] = useState(null);
  const [telegramAuthStatus, setTelegramAuthStatus] = useState(null);
  const [checkingTelegramAuth, setCheckingTelegramAuth] = useState(false);

  useEffect(() => {
    loadExpert();
    checkTelegramAuth();
    // Настройки оффера теперь загружаются через API в OfferSettings компоненте
    // и передаются через onSave callback
  }, [expertId]);

  const checkTelegramAuth = async () => {
    try {
      setCheckingTelegramAuth(true);
      const status = await telegramAPI.getAuthStatus();
      setTelegramAuthStatus(status);
    } catch (err) {
      console.warn('Could not check Telegram auth status:', err);
      setTelegramAuthStatus({ authorized: false });
    } finally {
      setCheckingTelegramAuth(false);
    }
  };

  const loadExpert = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts/${expertId}`);
      const expertData = response.data;
      setExpert(expertData);

      // Автоматически загружать сохраненный анализ
      if (expertData.analysis_profile) {
        setExpertAnalysis({
          expert_id: expertData.id,
          profile: expertData.analysis_profile,
          products: expertData.analysis_products,
          strengths: expertData.analysis_strengths,
          style: expertData.analysis_style,
          context: expertData.analysis_context
        });
        setAnalysisDate(expertData.analyzed_at);
      }

      // Автоматически загружать сохраненный оффер
      if (expertData.last_offer_text) {
        setOfferText(expertData.last_offer_text);
        setOfferTopic(expertData.last_offer_topic || '');
        setOfferDate(expertData.last_offer_created_at);
      }
    } catch (err) {
      console.error('Error loading expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки эксперта';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleBack = () => {
    navigate('/expert-selection');
  };

  const handleFieldSave = async (fieldName, value) => {
    try {
      const updateData = { [fieldName]: value };
      console.log('Saving field:', fieldName, 'with value:', value);
      const response = await axios.put(`${API_BASE_URL}/api/v1/experts/${expertId}`, updateData);
      console.log('Save response:', response.data);
      setExpert(response.data);
    } catch (err) {
      console.error('Error updating expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка обновления эксперта';
      throw new Error(errorMsg);
    }
  };

  const handleParseTelegram = async () => {
    if (!expert?.telegram) {
      setParseMessage({ type: 'error', text: 'У эксперта не указан Telegram канал' });
      return;
    }

    setParsing(true);
    setParseMessage(null);

    try {
      // Check if user is authorized in Telegram first
      try {
        const authStatus = await telegramAPI.getAuthStatus();
        setTelegramAuthStatus(authStatus); // Update status
        if (!authStatus.authorized) {
          setParseMessage({
            type: 'error',
            text: (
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
            )
          });
          setParsing(false);
          return;
        }
      } catch (authErr) {
        // If auth check fails, continue anyway - backend will handle it
        console.warn('Could not check Telegram auth status:', authErr);
      }

      const response = await axios.post(`${API_BASE_URL}/api/v1/experts/${expertId}/parse-telegram`);
      const { posts_count, message } = response.data;

      setParseMessage({
        type: 'success',
        text: message || `Успешно спарсено ${posts_count} постов`
      });

      // Reload expert data to get updated telegram_posts
      await loadExpert();
    } catch (err) {
      console.error('Error parsing Telegram:', err);
      let errorMsg = err.response?.data?.detail || err.message || 'Ошибка парсинга Telegram канала';
      const statusCode = err.response?.status;

      // Check if it's an auth error (403 or specific message)
      if (statusCode === 403 || errorMsg.includes('not authorized') || errorMsg.includes('key is not registered')) {
        setParseMessage({
          type: 'error',
          text: (
            <span>
              ⚠️ Telegram сессия не авторизована. Перейдите в{' '}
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
          )
        });
      } else {
        setParseMessage({
          type: 'error',
          text: `❌ ${errorMsg}`
        });
      }
    } finally {
      setParsing(false);
      // Clear message after 8 seconds (longer for link messages)
      setTimeout(() => {
        setParseMessage(null);
      }, 8000);
    }
  };

  const handleViewPosts = async () => {
    setViewingPosts(true);
    try {
      // Загружаем актуальные данные эксперта
      const expertResponse = await axios.get(`${API_BASE_URL}/api/v1/experts/${expertId}`);
      const currentExpert = expertResponse.data;
      
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts/${expertId}/telegram-posts`);
      const { posts, posts_count } = response.data;
      
      if (posts_count === 0 || !posts || posts.length === 0) {
        alert('Посты еще не спарсены. Нажмите "Парсить посты за месяц" сначала.');
        return;
      }
      
      // Показываем JSON в новом окне
      const jsonString = JSON.stringify(posts, null, 2);
      const newWindow = window.open();
      if (newWindow) {
        newWindow.document.write(`
          <html>
            <head>
              <title>Telegram Posts - ${escapeHtml(currentExpert?.name || 'Expert')}</title>
              <style>
                body {
                  font-family: 'Courier New', monospace;
                  padding: 20px;
                  background: #1a1a1a;
                  color: #ffffff;
                }
                pre {
                  background: #2a2a2a;
                  padding: 20px;
                  border-radius: 8px;
                  overflow-x: auto;
                  white-space: pre-wrap;
                  word-wrap: break-word;
                }
                h1 {
                  color: #4A90E2;
                }
                .info {
                  color: #a0a0a0;
                  margin-bottom: 20px;
                  line-height: 1.5;
                }
              </style>
            </head>
            <body>
              <h1>📱 Telegram Posts</h1>
              <div class="info">Эксперт: ${escapeHtml(currentExpert?.name || 'Unknown')}</div>
              <div class="info">Всего постов: ${posts_count}</div>
              <pre>${jsonString}</pre>
            </body>
          </html>
        `);
        newWindow.document.close();
      }
    } catch (err) {
      console.error('Error loading posts:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки постов';
      alert(`Ошибка: ${errorMsg}`);
    } finally {
      setViewingPosts(false);
    }
  };

  const handleAnalyzePosts = async () => {
    setAnalyzing(true);
    setAnalysisResult(null);
    
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts/${expertId}/telegram-posts`);
      const { posts, posts_count } = response.data;
      
      if (posts_count === 0 || !posts || posts.length === 0) {
        alert('Посты еще не спарсены. Нажмите "Парсить посты за месяц" сначала.');
        return;
      }
      
      // Вычисляем время 48 часов назад
      const now = new Date();
      const hours48Ago = new Date(now.getTime() - 48 * 60 * 60 * 1000);
      
      // Парсим даты постов и фильтруем
      const postsWithDates = posts.map(post => ({
        ...post,
        dateObj: new Date(post.date)
      }));
      
      // Находим посты за последние 48 часов
      const postsIn48Hours = postsWithDates.filter(post => post.dateObj >= hours48Ago);
      
      let selectedPost;
      
      if (postsIn48Hours.length > 0) {
        // Если есть посты в последние 48 часов - берем самый старый из них
        selectedPost = postsIn48Hours.reduce((oldest, current) => 
          current.dateObj < oldest.dateObj ? current : oldest
        );
      } else {
        // Если нет постов в последние 48 часов - берем самый последний пост
        selectedPost = postsWithDates.reduce((latest, current) => 
          current.dateObj > latest.dateObj ? current : latest
        );
      }
      
      // Считаем суммарное количество реакций
      const totalReactions = selectedPost.reactions 
        ? selectedPost.reactions.reduce((sum, reaction) => sum + (reaction.count || 0), 0)
        : 0;
      
      // Считаем отношение реакций к просмотрам в процентах
      const views = selectedPost.views || 0;
      const reactionPercentage = views > 0 
        ? ((totalReactions / views) * 100).toFixed(2)
        : '0.00';
      
      setAnalysisResult({
        post: selectedPost,
        totalReactions,
        views,
        reactionPercentage,
        isIn48Hours: postsIn48Hours.length > 0
      });
      
    } catch (err) {
      console.error('Error analyzing posts:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка анализа постов';
      alert(`Ошибка: ${errorMsg}`);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleAnalyzeExpert = async () => {
    setAnalyzingExpert(true);

    try {
      // Check if posts exist
      const postsResponse = await axios.get(`${API_BASE_URL}/api/v1/experts/${expertId}/telegram-posts`);
      const { posts_count } = postsResponse.data;

      if (posts_count === 0 || !postsResponse.data.posts || postsResponse.data.posts.length === 0) {
        alert('Сначала спарсите посты. Нажмите "Парсить посты за месяц" сначала.');
        setAnalyzingExpert(false);
        return;
      }

      // Call analyze endpoint
      const response = await axios.post(`${API_BASE_URL}/api/v1/experts/${expertId}/analyze`);
      setExpertAnalysis(response.data);
      setAnalysisDate(new Date().toISOString());

    } catch (err) {
      console.error('Error analyzing expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка анализа эксперта';
      alert(`Ошибка: ${errorMsg}`);
    } finally {
      setAnalyzingExpert(false);
    }
  };

  const handleGenerateOffer = async () => {
    if (!offerTopic.trim()) {
      alert('Пожалуйста, введите тему оффера');
      return;
    }

    // Предупреждение, если анализ эксперта не выполнен
    if (!expertAnalysis) {
      const shouldContinue = window.confirm(
        '⚠️ Анализ эксперта не выполнен. Оффер будет сгенерирован без учета анализа эксперта (общая информация, обучение, достижения).\n\n' +
        'Рекомендуется сначала выполнить анализ эксперта для более персонализированного оффера.\n\n' +
        'Продолжить генерацию без анализа?'
      );
      if (!shouldContinue) {
        return;
      }
    }

    setGeneratingOffer(true);
    try {
      const requestData = {
        topic: offerTopic.trim()
      };
      
      // Добавляем кастомный промпт из настроек, если есть
      if (offerSettings && offerSettings.systemPrompt) {
        requestData.system_prompt = offerSettings.systemPrompt;
      }

      // Добавляем пользовательский промпт из настроек, если есть
      if (offerSettings && offerSettings.userPrompt) {
        requestData.user_prompt = offerSettings.userPrompt;
      }
      
      // Добавляем данные анализа эксперта, если они есть
      if (expertAnalysis) {
        requestData.expert_analysis = {
          profile: expertAnalysis.profile,
          products: expertAnalysis.products,
          strengths: expertAnalysis.strengths,
          style: expertAnalysis.style,
          context: expertAnalysis.context
        };
      }
      
      const response = await axios.post(
        `${API_BASE_URL}/api/v1/experts/${expertId}/generate-offer`,
        requestData,
        {
          timeout: 120000, // 2 минуты
        }
      );

      if (response.data && response.data.offer) {
        setOfferText(response.data.offer);
      } else if (response.data && response.data.content) {
        setOfferText(response.data.content);
      } else {
        throw new Error('Неожиданный формат ответа от сервера');
      }

      // Установить дату
      setOfferDate(new Date().toISOString());
    } catch (err) {
      console.error('Error generating offer:', err);
      let errorMessage = 'Неизвестная ошибка';
      
      if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу.';
      } else if (err.code === 'ECONNREFUSED' || err.message?.includes('CONNECTION_REFUSED')) {
        errorMessage = 'Сервер недоступен. Убедитесь, что сервер запущен.';
      } else if (err.response) {
        if (err.response.status === 404) {
          // Endpoint еще не реализован - показываем заглушку
          errorMessage = 'Функция генерации оффера еще не реализована на сервере. Используйте ручной режим.';
        } else {
          errorMessage = err.response.data?.detail || err.response.data?.message || `Ошибка сервера: ${err.response.status}`;
        }
      } else if (err.message) {
        errorMessage = err.message;
      }
      
      alert(`Ошибка: ${errorMessage}`);
    } finally {
      setGeneratingOffer(false);
    }
  };

  const handleSaveManualOffer = async () => {
    if (!offerText.trim()) {
      alert('Оффер пустой');
      return;
    }

    try {
      await axios.post(
        `${API_BASE_URL}/api/v1/experts/${expertId}/save-offer`,
        {
          offer_text: offerText,
          topic: offerTopic || 'Ручной оффер'
        }
      );

      setOfferDate(new Date().toISOString());
      alert('Оффер сохранен!');
    } catch (error) {
      console.error('Error saving manual offer:', error);
      alert('Ошибка сохранения оффера');
    }
  };

  if (loading) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-loading">
          Загрузка информации об эксперте...
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-header">
          <button className="expert-detail-back-button" onClick={handleBack}>
            ← Назад к списку
          </button>
        </div>
        <div className="expert-detail-error">
          {error}
        </div>
      </div>
    );
  }

  if (!expert) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-header">
          <button className="expert-detail-back-button" onClick={handleBack}>
            ← Назад к списку
          </button>
        </div>
        <div className="expert-detail-error">
          Эксперт не найден
        </div>
      </div>
    );
  }

  return (
    <div className="expert-detail-container">
      <div className="expert-detail-header">
        <button className="expert-detail-back-button" onClick={handleBack}>
          ← Назад к списку
        </button>
        <h2 className="expert-detail-title">{expert.name}</h2>
      </div>

      <div className="expert-detail-content">
        <div className="expert-detail-section">
          <h3 className="expert-detail-section-title">Основная информация</h3>
          <div className="expert-detail-info-grid">
            <EditableField
              label="Имя"
              value={expert.name}
              fieldName="name"
              onSave={handleFieldSave}
              type="text"
              placeholder="Введите имя эксперта"
            />
            <EditableField
              label="Ниша"
              value={expert.niche}
              fieldName="niche"
              onSave={handleFieldSave}
              type="text"
              placeholder="Введите нишу эксперта"
            />
            <EditableField
              label="Приоритет"
              value={expert.priority}
              fieldName="priority"
              onSave={handleFieldSave}
              type="select"
              options={['Низкий', 'Средний', 'Высокий']}
              className="expert-detail-priority-wrapper"
              dataAttribute={expert.priority ? {
                name: 'data-priority',
                value: expert.priority === 'Низкий' ? 'low' : expert.priority === 'Средний' ? 'medium' : 'high'
              } : null}
            />
            <EditableField
              label="Описание"
              value={expert.description}
              fieldName="description"
              onSave={handleFieldSave}
              type="textarea"
              placeholder="Введите описание эксперта"
              className="expert-detail-description"
            />
          </div>
        </div>

        {/* Контакты и ссылки */}
        <div className="expert-detail-section">
          <h3 className="expert-detail-section-title">Контакты и ссылки</h3>
          <div className="expert-detail-info-grid">
            <EditableField
              label="Telegram"
              value={expert.telegram}
              fieldName="telegram"
              onSave={handleFieldSave}
              type="text"
              placeholder="@username или ссылка"
            />
            <EditableField
              label="YouTube"
              value={expert.youtube}
              fieldName="youtube"
              onSave={handleFieldSave}
              type="url"
              placeholder="https://youtube.com/..."
            />
          </div>
          {expert.telegram && (
            <div className="expert-detail-parse-section">
              {/* Telegram Auth Status Indicator */}
              <div className="telegram-auth-status-indicator" style={{ marginBottom: '12px' }}>
                {checkingTelegramAuth ? (
                  <div style={{
                    padding: '8px 12px',
                    background: '#f0f0f0',
                    borderRadius: '6px',
                    fontSize: '0.9rem',
                    color: '#666'
                  }}>
                    ⏳ Проверка авторизации Telegram...
                  </div>
                ) : telegramAuthStatus?.authorized ? (
                  <div style={{
                    padding: '8px 12px',
                    background: '#d4edda',
                    borderRadius: '6px',
                    border: '1px solid #c3e6cb',
                    fontSize: '0.9rem',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    color: '#155724'
                  }}>
                    <span>✅ Telegram авторизован</span>
                    {telegramAuthStatus.username && (
                      <span style={{ fontSize: '0.85rem', opacity: 0.8 }}>
                        (@{telegramAuthStatus.username})
                      </span>
                    )}
                  </div>
                ) : (
                  <div style={{
                    padding: '10px 14px',
                    background: '#fff3cd',
                    borderRadius: '6px',
                    border: '1px solid #ffc107',
                    fontSize: '0.9rem',
                    color: '#856404'
                  }}>
                    <span style={{ marginRight: '8px' }}>⚠️ Telegram не авторизован.</span>
                    <a
                      href="/settings"
                      style={{
                        color: '#0088cc',
                        textDecoration: 'underline',
                        fontWeight: 'bold',
                        cursor: 'pointer'
                      }}
                      onClick={(e) => {
                        e.preventDefault();
                        navigate('/settings');
                      }}
                    >
                      Перейти в Настройки
                    </a>
                  </div>
                )}
              </div>

              <div className="expert-detail-parse-buttons">
                <button
                  className="expert-detail-parse-button"
                  onClick={handleParseTelegram}
                  disabled={parsing || !telegramAuthStatus?.authorized}
                  title={
                    !telegramAuthStatus?.authorized
                      ? "Сначала авторизуйтесь в Telegram через Настройки"
                      : "Парсить посты из Telegram канала за последние 6 месяцев"
                  }
                >
                  {parsing ? '⏳ Парсинг...' : '📥 Парсить посты за 6 месяцев'}
                </button>
                <button
                  className="expert-detail-view-posts-button"
                  onClick={handleViewPosts}
                  disabled={viewingPosts}
                  title="Просмотреть спарсенные посты в JSON формате"
                >
                  {viewingPosts ? '⏳ Загрузка...' : '👁️ Просмотреть посты'}
                </button>
                <button
                  className="expert-detail-analyze-button"
                  onClick={handleAnalyzePosts}
                  disabled={analyzing}
                  title="Анализ постов: проверка просмотров за 48 часов"
                >
                  {analyzing ? '⏳ Анализ...' : '📊 Анализ постов'}
                </button>
                <button
                  className="expert-detail-analyze-expert-button"
                  onClick={handleAnalyzeExpert}
                  disabled={analyzingExpert}
                  title="Анализ эксперта: общая информация, обучение, оффер"
                >
                  {analyzingExpert
                    ? '⏳ Анализ...'
                    : (expertAnalysis ? '🔄 Обновить анализ' : '🤖 Анализ эксперта')
                  }
                </button>
              </div>
              {expertAnalysis && analysisDate && (
                <div className="analysis-status">
                  ✅ Анализ выполнен {new Date(analysisDate).toLocaleString('ru-RU')}
                </div>
              )}
              {parseMessage && (
                <div className={`expert-detail-parse-message expert-detail-parse-message-${parseMessage.type}`}>
                  {parseMessage.type === 'success' ? '✓' : '✕'} {parseMessage.text}
                </div>
              )}
              {analysisResult && (
                <div className="expert-detail-analysis-result">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', paddingBottom: '12px', borderBottom: '2px solid #3a3a3a' }}>
                    <h4 style={{ margin: 0 }}>📊 Аналитика</h4>
                    <button
                      onClick={() => setAnalysisResult(null)}
                      style={{
                        background: 'transparent',
                        border: 'none',
                        color: '#a0a0a0',
                        fontSize: '24px',
                        cursor: 'pointer',
                        padding: '0 8px',
                        lineHeight: '1',
                        transition: 'color 0.2s'
                      }}
                      onMouseEnter={(e) => e.target.style.color = '#ffffff'}
                      onMouseLeave={(e) => e.target.style.color = '#a0a0a0'}
                      title="Закрыть анализ постов"
                    >
                      ×
                    </button>
                  </div>
                  
                  <div className="analysis-section">
                    <h5 className="analysis-section-title">📝 Информация о посте</h5>
                    <div className="analysis-post-info">
                      <div className="analysis-info-row">
                        <span className="analysis-label">Дата публикации:</span>
                        <span className="analysis-value">{new Date(analysisResult.post.date).toLocaleString('ru-RU')}</span>
                      </div>
                      <div className="analysis-info-row">
                        <span className="analysis-label">Просмотры:</span>
                        <span className="analysis-value">{analysisResult.views.toLocaleString()}</span>
                      </div>
                      <div className="analysis-info-row">
                        <span className="analysis-label">Статус:</span>
                        <span className="analysis-value">
                          {analysisResult.isIn48Hours 
                            ? 'Пост в последние 48 часов (выбран самый старый)' 
                            : 'Постов в последние 48 часов нет (выбран самый последний)'}
                        </span>
                      </div>
                    </div>
                  </div>

                  <div className="analysis-section">
                    <h5 className="analysis-section-title">💚 Вовлеченность</h5>
                    <div className="analysis-engagement">
                      <div className="analysis-metric">
                        <div className="analysis-metric-label">Просмотры</div>
                        <div className="analysis-metric-value analysis-metric-views">{analysisResult.views.toLocaleString()}</div>
                      </div>
                      <div className="analysis-metric">
                        <div className="analysis-metric-label">Суммарные реакции</div>
                        <div className="analysis-metric-value">{analysisResult.totalReactions.toLocaleString()}</div>
                      </div>
                      <div className="analysis-metric">
                        <div className="analysis-metric-label">Отношение реакций к просмотрам</div>
                        <div className="analysis-metric-value analysis-metric-percentage">{analysisResult.reactionPercentage}%</div>
                      </div>
                    </div>
                  </div>
                </div>
              )}
              {expertAnalysis && (
                <div className="expert-detail-expert-analysis">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', paddingBottom: '12px', borderBottom: '2px solid #3a3a3a' }}>
                    <h4 style={{ margin: 0 }}>📋 Общая информация о эксперте</h4>
                    <button
                      onClick={() => setExpertAnalysis(null)}
                      style={{
                        background: 'transparent',
                        border: 'none',
                        color: '#a0a0a0',
                        fontSize: '24px',
                        cursor: 'pointer',
                        padding: '0 8px',
                        lineHeight: '1',
                        transition: 'color 0.2s'
                      }}
                      onMouseEnter={(e) => e.target.style.color = '#ffffff'}
                      onMouseLeave={(e) => e.target.style.color = '#a0a0a0'}
                      title="Закрыть анализ эксперта"
                    >
                      ×
                    </button>
                  </div>
                  
                  <div className="expert-analysis-cards">
                    <div className="expert-analysis-card">
                      <h5 className="expert-analysis-card-title">👤 Профиль эксперта</h5>
                      <div className="expert-analysis-card-content">
                        {expertAnalysis.profile || 'Информация не найдена'}
                      </div>
                    </div>

                    <div className="expert-analysis-card">
                      <h5 className="expert-analysis-card-title">🛍️ Продуктовая линейка</h5>
                      <div className="expert-analysis-card-content">
                        {expertAnalysis.products || 'Информация не найдена'}
                      </div>
                    </div>

                    <div className="expert-analysis-card">
                      <h5 className="expert-analysis-card-title">💪 Сильные стороны</h5>
                      <div className="expert-analysis-card-content">
                        {expertAnalysis.strengths || 'Информация не найдена'}
                      </div>
                    </div>

                    <div className="expert-analysis-card">
                      <h5 className="expert-analysis-card-title">🎨 Стиль и ценности</h5>
                      <div className="expert-analysis-card-content">
                        {expertAnalysis.style || 'Информация не найдена'}
                      </div>
                    </div>

                    <div className="expert-analysis-card">
                      <h5 className="expert-analysis-card-title">🎯 Контекст для оффера</h5>
                      <div className="expert-analysis-card-content">
                        {expertAnalysis.context || 'Информация не найдена'}
                      </div>
                    </div>
                  </div>
                </div>
              )}
              
              {/* Интерфейс для написания оффера */}
              <div className="expert-detail-offer-section">
                <div className="expert-detail-offer-header">
                  <h4 className="expert-detail-offer-title">✍️ Написание оффера</h4>
                  <div className="expert-detail-offer-tabs-wrapper">
                    <div className="expert-detail-offer-tabs">
                      <button
                        className={`expert-detail-offer-tab ${offerMode === 'manual' ? 'active' : ''}`}
                        onClick={() => setOfferMode('manual')}
                      >
                        ✏️ Ручной режим
                      </button>
                      <button
                        className={`expert-detail-offer-tab ${offerMode === 'ai' ? 'active' : ''}`}
                        onClick={() => setOfferMode('ai')}
                      >
                        🤖 Режим ИИ
                      </button>
                    </div>
                    <button
                      className="expert-detail-offer-settings-btn"
                      onClick={() => setOfferSettingsOpen(true)}
                      title="Настройки промпта"
                    >
                      ⚙️
                    </button>
                  </div>
                </div>

                {offerText && offerDate && (
                  <div className="offer-status">
                    💾 Оффер сохранен {new Date(offerDate).toLocaleString('ru-RU')}
                  </div>
                )}

                {offerMode === 'ai' && (
                  <div className="expert-detail-offer-ai-controls">
                    {!expertAnalysis && (
                      <div className="expert-detail-offer-warning">
                        ⚠️ Для более персонализированного оффера рекомендуется сначала выполнить <strong>Анализ эксперта</strong>
                      </div>
                    )}
                    <label htmlFor="offer-topic-input">Тема оффера:</label>
                    <textarea
                      id="offer-topic-input"
                      className="expert-detail-offer-topic-input"
                      value={offerTopic}
                      onChange={(e) => setOfferTopic(e.target.value)}
                      placeholder="Введите тему, на которую должен быть оффер (например: 'Курс по маркетингу для начинающих')"
                      rows={2}
                      disabled={generatingOffer}
                    />
                    <button
                      className="expert-detail-offer-generate-btn"
                      onClick={handleGenerateOffer}
                      disabled={generatingOffer || !offerTopic.trim()}
                    >
                      {generatingOffer ? '⏳ Генерация...' : '🚀 Сгенерировать оффер'}
                    </button>
                  </div>
                )}

                {offerMode === 'manual' && offerText && (
                  <div className="expert-detail-offer-manual-controls">
                    <button
                      className="expert-detail-offer-save-btn"
                      onClick={handleSaveManualOffer}
                    >
                      💾 Сохранить оффер
                    </button>
                  </div>
                )}

                <div className="expert-detail-offer-wrapper">
                  <div className="expert-detail-offer-left">
                    <label htmlFor="offer-textarea">Текст оффера:</label>
                    <textarea
                      id="offer-textarea"
                      className="expert-detail-offer-textarea"
                      value={offerText}
                      onChange={(e) => setOfferText(e.target.value)}
                      placeholder="Введите текст оффера здесь..."
                      rows={15}
                      disabled={generatingOffer}
                    />
                  </div>
                  <div className="expert-detail-offer-right">
                    <label>Предпросмотр Telegram</label>
                    <TelegramPreview text={offerText} />
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      <OfferSettings
        isOpen={offerSettingsOpen}
        onClose={() => setOfferSettingsOpen(false)}
        onSave={(settings) => {
          setOfferSettings(settings);
        }}
      />
    </div>
  );
}

export default ExpertDetail;
