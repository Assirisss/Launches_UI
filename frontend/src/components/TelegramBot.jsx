import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import telegramBotAPI from '../api/telegramBot';
import { getMaterials, uploadMaterial } from '../api/materials';
import './TelegramBot.css';
import './ExpertWorkspace.css';

const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50 MB (Telegram API limit)
const STATUS_POLL_INTERVAL = 30000; // 30 seconds

const TelegramBot = () => {
  const navigate = useNavigate();
  const [bot, setBot] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [botStatus, setBotStatus] = useState(null);
  const [responses, setResponses] = useState([]);
  const [stats, setStats] = useState(null);
  const [distribution, setDistribution] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('overview'); // overview, responses, charts

  // Form states
  const [botName, setBotName] = useState('');
  const [botToken, setBotToken] = useState('');
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);

  // Double-click protection
  const [submitting, setSubmitting] = useState(false);

  // Message customization states
  const [welcomeMessage, setWelcomeMessage] = useState('Добро пожаловать! 👋');
  const [completionMessage, setCompletionMessage] = useState('Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены.');
  const [alreadyCompletedMessage, setAlreadyCompletedMessage] = useState('Вы уже прошли опрос. Спасибо за участие! ✅');
  const [completionMediaId, setCompletionMediaId] = useState('');
  const [completionMediaType, setCompletionMediaType] = useState('');
  const [materials, setMaterials] = useState([]);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [success, setSuccess] = useState(null);
  const fileInputRef = useRef(null);

  // Toggle states for collapsible sections
  const [showWelcome, setShowWelcome] = useState(false);
  const [showFile, setShowFile] = useState(false);
  const [showFinalMessage, setShowFinalMessage] = useState(false);

  useEffect(() => {
    loadBotData();
  }, []);

  // Auto-refresh status when bot is running
  useEffect(() => {
    if (botStatus?.status !== 'running') return;

    const interval = setInterval(async () => {
      try {
        const status = await telegramBotAPI.getBotStatus();
        setBotStatus(status);
        const statsData = await telegramBotAPI.getResponseStats();
        setStats(statsData);
      } catch (err) {
        // Silently ignore polling errors
      }
    }, STATUS_POLL_INTERVAL);

    return () => clearInterval(interval);
  }, [botStatus?.status]);

  const loadBotData = async () => {
    try {
      setLoading(true);
      setError(null);

      let loadedBot = null;

      // Load bot config
      try {
        const botData = await telegramBotAPI.getBot();
        loadedBot = botData.bot;
        setBot(botData.bot);
        setQuestions(botData.questions || []);
        setBotName(botData.bot?.name || '');

        // Load message fields
        setWelcomeMessage(botData.bot?.welcome_message || 'Добро пожаловать! 👋');
        setCompletionMessage(botData.bot?.completion_message || 'Спасибо за участие в опросе! ✅\n\nВаши ответы сохранены.');
        setAlreadyCompletedMessage(botData.bot?.already_completed_message || 'Вы уже прошли опрос. Спасибо за участие! ✅');
        setCompletionMediaId(botData.bot?.completion_media_id || '');
        setCompletionMediaType(botData.bot?.completion_media_type || '');
      } catch (err) {
        if (err.response?.status !== 404) {
          throw err;
        }
        // Bot not configured yet
        setBot(null);
        setQuestions([]);
      }

      // Load materials for media selection
      try {
        const materialsData = await getMaterials();
        setMaterials(Array.isArray(materialsData) ? materialsData : []);
      } catch (err) {
        console.warn('Failed to load materials:', err);
      }

      // Load bot status
      try {
        const status = await telegramBotAPI.getBotStatus();
        setBotStatus(status);
      } catch (err) {
        console.warn('Failed to load bot status:', err);
      }

      // Load responses if bot exists
      if (loadedBot) {
        try {
          const responsesData = await telegramBotAPI.getResponses(0, 50);
          setResponses(responsesData.responses || []);

          const statsData = await telegramBotAPI.getResponseStats();
          setStats(statsData);
        } catch (err) {
          console.warn('Failed to load responses:', err);
        }
      }

    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка загрузки данных');
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];

    if (!file) {
      return;
    }

    // Validate file size (Telegram API limit: 50 MB)
    if (file.size > MAX_FILE_SIZE) {
      setError(`Файл слишком большой (${(file.size / 1024 / 1024).toFixed(1)} МБ). Максимальный размер: 50 МБ.`);
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    try {
      setIsUploading(true);
      setUploadProgress(0);
      setError(null);

      const result = await uploadMaterial(file, null, (progress) => {
        setUploadProgress(progress);
      });

      // Reload materials
      const materialsData = await getMaterials();
      setMaterials(Array.isArray(materialsData) ? materialsData : []);

      // Auto-select uploaded file
      setCompletionMediaId(result.id);

      // Auto-detect media type based on MIME type
      const mimeType = result.mime_type || '';
      if (mimeType.startsWith('image/')) {
        setCompletionMediaType('photo');
      } else if (mimeType.startsWith('video/')) {
        setCompletionMediaType('video');
      } else {
        setCompletionMediaType('document');
      }

      setSuccess(`Файл "${result.filename}" успешно загружен!`);
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка загрузки файла');
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
    }
  };

  const handleCreateBot = async (e) => {
    e.preventDefault();
    if (submitting) return;
    try {
      setSubmitting(true);
      setLoading(true);
      setError(null);

      if (questions.length === 0) {
        setError('Добавьте хотя бы один вопрос');
        return;
      }

      const botData = {
        name: botName,
        bot_token: botToken,
        welcome_message: welcomeMessage,
        completion_message: completionMessage,
        already_completed_message: alreadyCompletedMessage,
        completion_media_id: completionMediaId || null,
        completion_media_type: completionMediaType || null,
        questions: questions.map((q, idx) => ({
          question_text: q.question_text,
          question_order: idx,
          options: q.options.map((opt, optIdx) => ({
            option_text: opt.option_text,
            option_order: optIdx
          }))
        }))
      };

      await telegramBotAPI.createBot(botData);
      await loadBotData();
      setBotToken(''); // Clear token for security
      setSuccess('Бот успешно создан!');
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка создания бота');
    } finally {
      setLoading(false);
      setSubmitting(false);
    }
  };

  const handleStartBot = async () => {
    if (submitting) return;
    try {
      setSubmitting(true);
      setLoading(true);
      setError(null);
      await telegramBotAPI.startBot();
      await loadBotData();
      setSuccess('Бот запущен!');
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка запуска бота');
    } finally {
      setLoading(false);
      setSubmitting(false);
    }
  };

  const handleStopBot = async () => {
    if (submitting) return;
    try {
      setSubmitting(true);
      setLoading(true);
      setError(null);
      await telegramBotAPI.stopBot();
      await loadBotData();
      setSuccess('Бот остановлен!');
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка остановки бота');
    } finally {
      setLoading(false);
      setSubmitting(false);
    }
  };

  const handleDeleteBot = async () => {
    if (submitting) return;
    setShowDeleteConfirm(false);

    try {
      setSubmitting(true);
      setLoading(true);
      setError(null);
      await telegramBotAPI.deleteBot();
      await loadBotData();
      setBotName('');
      setBotToken('');
      setQuestions([]);
      setSuccess('Бот удален!');
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка удаления бота');
    } finally {
      setLoading(false);
      setSubmitting(false);
    }
  };

  const handleExportCSV = async () => {
    try {
      const blob = await telegramBotAPI.exportResponsesCSV();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `bot_responses_${new Date().toISOString().split('T')[0]}.csv`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка экспорта');
    }
  };

  const loadChartData = async () => {
    try {
      const distributionData = await telegramBotAPI.getAnswerDistribution();
      setDistribution(distributionData);
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка загрузки графиков');
    }
  };

  const addQuestion = () => {
    setQuestions([...questions, {
      id: `new-${Date.now()}`,
      question_text: '',
      question_order: questions.length,
      options: [{ option_text: '', option_order: 0 }]
    }]);
  };

  const updateQuestion = (index, field, value) => {
    const updated = [...questions];
    updated[index] = { ...updated[index], [field]: value };
    setQuestions(updated);
  };

  const deleteQuestionAtIndex = (index) => {
    const updated = questions.filter((_, i) => i !== index);
    setQuestions(updated);
  };

  const addOption = (questionIndex) => {
    const updated = [...questions];
    updated[questionIndex].options.push({
      option_text: '',
      option_order: updated[questionIndex].options.length
    });
    setQuestions(updated);
  };

  const updateOption = (questionIndex, optionIndex, value) => {
    const updated = [...questions];
    updated[questionIndex].options[optionIndex].option_text = value;
    setQuestions(updated);
  };

  const deleteOption = (questionIndex, optionIndex) => {
    const updated = [...questions];
    updated[questionIndex].options = updated[questionIndex].options.filter((_, i) => i !== optionIndex);
    setQuestions(updated);
  };

  const getWeeklyData = (dailyDistribution) => {
    const days = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
    const now = new Date();
    const weekData = Array(7).fill(0);
    (dailyDistribution || []).forEach(entry => {
      const date = new Date(entry.date + 'T00:00:00');
      const diffDays = Math.floor((now - date) / 86400000);
      if (diffDays >= 0 && diffDays < 7) {
        weekData[(date.getDay() + 6) % 7] += entry.count;
      }
    });
    const max = Math.max(...weekData, 1);
    return days.map((day, i) => ({ day, count: weekData[i], pct: (weekData[i] / max) * 100 }));
  };

  if (loading && !bot) {
    return <div className="telegram-bot-container"><div className="loading">Загрузка...</div></div>;
  }

  return (
    <div className="telegram-bot-container">
      <button className="workspace-back-btn" onClick={() => navigate('/expert-workspace')} style={{ marginBottom: '16px' }}>
        ← Рабочий стол
      </button>
      <div className="telegram-bot-header">
        <h1>Telegram Бот-опросник</h1>
        <p className="subtitle">Профессиональные инструменты для сбора данных в Telegram</p>
      </div>

      {error && (
        <div className="error-message">
          <span>{error}</span>
          <div style={{ display: 'flex', gap: '8px', marginLeft: 'auto' }}>
            <button onClick={() => { setError(null); loadBotData(); }} className="error-close" title="Повторить загрузку">↻</button>
            <button onClick={() => setError(null)} className="error-close">×</button>
          </div>
        </div>
      )}

      {success && (
        <div className="success-message">
          <span>✅ {success}</span>
          <button onClick={() => setSuccess(null)} className="error-close">×</button>
        </div>
      )}

      {!bot ? (
        /* Create Bot Form */
        <div className="bot-create-section">
          <div className="info-card">
            <h3>Быстрый старт</h3>
            <ol>
              <li>Создайте бота через <strong>@BotFather</strong> в Telegram</li>
              <li>Скопируйте токен и вставьте ниже</li>
            </ol>
          </div>

          <form onSubmit={handleCreateBot} className="bot-form" autoComplete="new-password">
            <div className="form-group">
              <label>Название бота</label>
              <input
                type="text"
                value={botName}
                onChange={(e) => setBotName(e.target.value)}
                placeholder="Например: Опрос о качестве сервиса"
                autoComplete="off"
                required
              />
            </div>

            <div className="form-group">
              <label>API Token</label>
              <input
                type="text"
                value={botToken}
                onChange={(e) => setBotToken(e.target.value)}
                placeholder="1234567890:ABCdefGHIjklMNOpqrsTUVwxyz"
                autoComplete="new-password"
                data-lpignore="true"
                data-1p-ignore="true"
                data-form-type="other"
                spellCheck="false"
                required
              />
              <small>Токен используется только для связи с серверами Telegram и надежно зашифрован.</small>
            </div>

            <div style={{ marginTop: '24px' }}>
              <button type="button" className="toggle-btn" onClick={() => setShowWelcome(!showWelcome)}>
                <span className="toggle-icon">{showWelcome ? '−' : '+'}</span>
                Приветственное сообщение
              </button>
              {showWelcome && (
                <div className="toggle-section">
                  <div className="form-group">
                    <textarea
                      value={welcomeMessage}
                      onChange={(e) => setWelcomeMessage(e.target.value)}
                      placeholder="Добро пожаловать! 👋"
                      rows="3"
                      maxLength={4096}
                      style={{ fontFamily: 'inherit' }}
                    />
                    <small>Отображается перед первым вопросом. Поддерживает HTML: &lt;b&gt;жирный&lt;/b&gt;, &lt;i&gt;курсив&lt;/i&gt;, &lt;a href="url"&gt;ссылка&lt;/a&gt;</small>
                  </div>
                </div>
              )}

              <button type="button" className="toggle-btn" onClick={() => setShowFile(!showFile)}>
                <span className="toggle-icon">{showFile ? '−' : '+'}</span>
                Файл завершения
              </button>
              {showFile && (
                <div className="toggle-section">
                  <div className="form-group">
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/*,video/*,.pdf,.doc,.docx,.zip"
                      onChange={handleFileUpload}
                      style={{ display: 'none' }}
                    />

                    <div className="upload-controls">
                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        className="btn-secondary"
                        disabled={isUploading}
                      >
                        {isUploading ? `Загрузка... ${uploadProgress}%` : 'Загрузить файл'}
                      </button>
                      {materials.length > 0 && (
                        <span className="upload-hint">
                          или выберите из загруженных ({materials.length})
                        </span>
                      )}
                    </div>

                    {isUploading && uploadProgress > 0 && (
                      <div className="progress-bar">
                        <div className="progress-fill" style={{ width: `${uploadProgress}%` }} />
                      </div>
                    )}

                    <div className="select-row">
                      <select
                        className="select-file"
                        value={completionMediaId}
                        onChange={(e) => setCompletionMediaId(e.target.value)}
                        disabled={isUploading}
                      >
                        <option value="">Без медиафайла</option>
                        {materials.map(material => (
                          <option key={material.id} value={material.id}>
                            {material.filename} ({(material.file_size / 1024).toFixed(0)} KB)
                          </option>
                        ))}
                      </select>

                      <select
                        className="select-type"
                        value={completionMediaType}
                        onChange={(e) => setCompletionMediaType(e.target.value)}
                        disabled={!completionMediaId || isUploading}
                      >
                        <option value="">Тип</option>
                        <option value="photo">Фото</option>
                        <option value="video">Видео</option>
                        <option value="document">Документ</option>
                      </select>
                    </div>
                    <small>Файл, который будет отправлен вместе с финальным сообщением. До 10 MB.</small>
                  </div>
                </div>
              )}

              <button type="button" className="toggle-btn" onClick={() => setShowFinalMessage(!showFinalMessage)}>
                <span className="toggle-icon">{showFinalMessage ? '−' : '+'}</span>
                Финальное сообщение
              </button>
              {showFinalMessage && (
                <div className="toggle-section">
                  <div className="form-group">
                    <label>Сообщение после завершения</label>
                    <textarea
                      value={completionMessage}
                      onChange={(e) => setCompletionMessage(e.target.value)}
                      placeholder="Спасибо за участие в опросе! ✅"
                      rows="3"
                      maxLength={4096}
                      style={{ fontFamily: 'inherit' }}
                    />
                    <small>Отображается после ответа на последний вопрос.</small>
                  </div>

                  <div className="form-group">
                    <label>Сообщение для повторного запуска</label>
                    <textarea
                      value={alreadyCompletedMessage}
                      onChange={(e) => setAlreadyCompletedMessage(e.target.value)}
                      placeholder="Вы уже прошли опрос. Спасибо за участие! ✅"
                      rows="2"
                      maxLength={4096}
                      style={{ fontFamily: 'inherit' }}
                    />
                    <small>Отображается если пользователь уже завершил опрос и отправляет /start снова.</small>
                  </div>
                </div>
              )}
            </div>

            <div className="questions-section">
              <div className="section-header">
                <h3>Вопросы</h3>
                <button type="button" onClick={addQuestion} className="btn-add">
                  <span>+</span> Добавить вопрос
                </button>
              </div>

              {questions.map((question, qIndex) => (
                <div key={qIndex} className="question-card">
                  <div className="question-header">
                    <span className="question-number">Вопрос {qIndex + 1}</span>
                    <button
                      type="button"
                      onClick={() => deleteQuestionAtIndex(qIndex)}
                      className="btn-delete-small"
                    >
                      Удалить
                    </button>
                  </div>

                  <div className="form-group">
                    <label>Текст вопроса</label>
                    <textarea
                      value={question.question_text}
                      onChange={(e) => updateQuestion(qIndex, 'question_text', e.target.value)}
                      placeholder="О чем вы хотите спросить пользователя?"
                      required
                    />
                  </div>

                  <div className="options-section">
                    <label>Варианты ответов</label>
                    {question.options.map((option, oIndex) => (
                      <div key={oIndex} className="option-row">
                        <input
                          type="text"
                          value={option.option_text}
                          onChange={(e) => updateOption(qIndex, oIndex, e.target.value)}
                          placeholder={`Вариант ${oIndex + 1}`}
                          required
                        />
                        {question.options.length > 1 && (
                          <button
                            type="button"
                            onClick={() => deleteOption(qIndex, oIndex)}
                            className="btn-delete-option"
                          >
                            ×
                          </button>
                        )}
                      </div>
                    ))}
                    <button
                      type="button"
                      onClick={() => addOption(qIndex)}
                      className="btn-add-option"
                    >
                      <span>+</span> Добавить вариант
                    </button>
                  </div>
                </div>
              ))}

              {questions.length === 0 && (
                <div className="empty-state">
                  Добавьте свой первый вопрос, чтобы начать опрос
                </div>
              )}
            </div>

            <button type="submit" className="btn-primary btn-large" disabled={loading || submitting}>
              {loading ? 'Создание...' : 'Создать бота'}
            </button>
          </form>
        </div>
      ) : (
        /* Bot Management */
        <div className="bot-management">
          {activeTab === 'overview' && (
            <div className="bot-overview">
              {/* LEFT — Config */}
              <div className="bot-overview-left">
                {/* Bot settings card */}
                <div className="bot-glass-card">
                  <div className="bot-glass-card-title">Настройки бота</div>

                  {/* Name field */}
                  <div className="bot-field">
                    <div className="bot-field-label">Имя бота</div>
                    <div className="bot-field-value">@{bot.name}</div>
                  </div>

                  {/* Token field */}
                  <div className="bot-field">
                    <div className="bot-field-label">Токен</div>
                    <div className="bot-field-value bot-field-mono">
                      {'*'.repeat(8)}...{'*'.repeat(8)}
                    </div>
                  </div>

                  {/* Status toggle */}
                  <div className="bot-status-toggle">
                    <button
                      className={`bot-toggle ${botStatus?.status === 'running' ? 'bot-toggle-on' : ''}`}
                      onClick={botStatus?.status === 'running' ? handleStopBot : handleStartBot}
                      disabled={loading || submitting}
                    >
                      <div className="bot-toggle-thumb" />
                    </button>
                    <span className={`bot-toggle-label ${botStatus?.status === 'running' ? 'bot-toggle-label-on' : ''}`}>
                      {botStatus?.status === 'running' ? 'Активен' : 'Неактивен'}
                    </span>
                  </div>

                  {botStatus?.error_message && (
                    <div className="error-details">{botStatus.error_message}</div>
                  )}

                  {botStatus?.status !== 'running' && (
                    <button
                      onClick={() => setShowDeleteConfirm(true)}
                      className="btn-secondary bot-delete-btn"
                      disabled={loading || submitting}
                    >
                      Удалить бота
                    </button>
                  )}
                </div>

                {/* Questions card */}
                <div className="bot-glass-card">
                  <div className="bot-glass-card-title">Вопросы опроса</div>
                  {questions.length > 0 ? (
                    <div className="bot-questions-list">
                      {questions.map((question, i) => (
                        <div key={question.id || i} className="bot-question-row">
                          <div className="bot-question-number">{i + 1}</div>
                          <span className="bot-question-text">{question.question_text}</span>
                          <span className="bot-question-badge">
                            {question.options && question.options.length > 0 ? 'Выбор' : 'Текст'}
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="empty-state" style={{ padding: '20px' }}>Нет вопросов</div>
                  )}
                </div>
              </div>

              {/* RIGHT — Stats */}
              <div className="bot-overview-right">
                {/* 3 stat cards */}
                <div className="bot-stat-cards">
                  <div className="bot-stat-card">
                    <div className="bot-stat-value" style={{ color: '#34c759' }}>
                      {stats?.completed_responses || 0}
                    </div>
                    <div className="bot-stat-label">Прошли опрос</div>
                  </div>
                  <div className="bot-stat-card">
                    <div className="bot-stat-value" style={{ color: '#ff9f0a' }}>
                      {(stats?.total_responses || 0) - (stats?.completed_responses || 0)}
                    </div>
                    <div className="bot-stat-label">В процессе</div>
                  </div>
                  <div className="bot-stat-card">
                    <div className="bot-stat-value" style={{ color: '#007aff' }}>
                      {stats?.completion_rate ? `${stats.completion_rate.toFixed(1)}%` : '0%'}
                    </div>
                    <div className="bot-stat-label">Конверсия</div>
                  </div>
                </div>

                {/* Weekly chart */}
                <div className="bot-glass-card bot-chart-card">
                  <div className="bot-glass-card-title">Ответы за неделю</div>
                  <div className="bot-chart-bars">
                    {getWeeklyData(stats?.daily_distribution).map((item) => (
                      <div key={item.day} className="bot-chart-col">
                        <div className="bot-chart-bar-wrap">
                          <div
                            className="bot-chart-bar"
                            style={{ height: `${item.pct}%` }}
                          />
                        </div>
                        <span className="bot-chart-day">{item.day}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Navigation buttons */}
                <div className="bot-nav-buttons">
                  <button className="bot-nav-btn" onClick={() => setActiveTab('responses')}>
                    Ответы ({stats?.total_responses || 0})
                  </button>
                  <button className="bot-nav-btn" onClick={() => {
                    setActiveTab('charts');
                    loadChartData();
                  }}>
                    Аналитика
                  </button>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'responses' && (
            <div className="responses-tab">
              <button className="bot-overview-back" onClick={() => setActiveTab('overview')}>← Обзор</button>
              <div className="responses-header">
                <h3>Активность пользователей</h3>
                <button onClick={handleExportCSV} className="btn-secondary">
                  📥 Экспорт CSV
                </button>
              </div>

              {stats && (
                <div className="stats-cards">
                  <div className="stat-card">
                    <div className="stat-value">{stats.total_responses}</div>
                    <div className="stat-label">Всего</div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-value">{stats.completed_responses}</div>
                    <div className="stat-label">Завершено</div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-value">{stats.completion_rate.toFixed(1)}%</div>
                    <div className="stat-label">Конверсия</div>
                  </div>
                </div>
              )}

              <div className="responses-table">
                {responses.length > 0 ? (
                  <table>
                    <thead>
                      <tr>
                        <th>Пользователь</th>
                        <th>Дата</th>
                        <th>Детали</th>
                      </tr>
                    </thead>
                    <tbody>
                      {responses.map((response) => (
                        <tr key={response.id}>
                          <td>
                            <strong>@{response.telegram_username || response.telegram_user_id}</strong>
                            <div className="response-username">
                              {response.telegram_first_name} {response.telegram_last_name}
                            </div>
                          </td>
                          <td>{new Date(response.completed_at).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' })}</td>
                          <td>
                            <details>
                              <summary>Показать</summary>
                              <div className="response-details">
                                {Object.entries(response.responses).map(([key, value]) => (
                                  <div key={key} className="response-item">
                                    <strong>{key}:</strong> {value}
                                  </div>
                                ))}
                              </div>
                            </details>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <div className="empty-state">Данные об ответах появятся здесь после запуска бота</div>
                )}
              </div>
            </div>
          )}

          {activeTab === 'charts' && (
            <div className="charts-tab">
              <button className="bot-overview-back" onClick={() => setActiveTab('overview')}>← Обзор</button>
              <div className="charts-header">
                <h3>Распределение ответов</h3>
              </div>

              {distribution && distribution.questions && distribution.questions.length > 0 ? (
                <div className="charts-container">
                  {distribution.questions.map((questionData, index) => {
                    const COLORS = ['#0a84ff', '#30d158', '#ff9f0a', '#ff453a', '#5ac8fa', '#64d2ff', '#ffd60a'];

                    return (
                      <div key={questionData.question_key} className="chart-card">
                        <h4>Вопрос {questionData.question_index + 1}</h4>
                        <p className="chart-question-text">{questionData.question_text}</p>
                        <p className="chart-info">Участий: {questionData.total_responses}</p>

                        <ResponsiveContainer width="100%" height={180}>
                          <BarChart data={questionData.answers} margin={{ top: 10, right: 10, left: -15, bottom: 5 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#333" vertical={false} />
                            <XAxis
                              dataKey="answer"
                              hide={true}
                            />
                            <YAxis tick={{ fontSize: 10, fill: '#8e8e93' }} />
                            <Tooltip
                              contentStyle={{ 
                                backgroundColor: 'rgba(28, 28, 30, 0.9)', 
                                border: '1px solid rgba(255,255,255,0.1)',
                                borderRadius: '8px',
                                color: '#fff'
                              }}
                              itemStyle={{ color: '#fff' }}
                              labelStyle={{ display: 'none' }}
                            />
                            <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                              {questionData.answers.map((entry, index) => (
                                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                              ))}
                            </Bar>
                          </BarChart>
                        </ResponsiveContainer>

                        <div className="answer-stats">
                          {questionData.answers.map((answer, idx) => (
                            <div key={idx} className="stat-item">
                              <span className="stat-label">
                                <span style={{ color: COLORS[idx % COLORS.length], marginRight: '6px' }}>●</span>
                                {answer.answer}
                              </span>
                              <span className="stat-value">
                                {answer.count} ({answer.percentage}%)
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="empty-state">
                  {distribution === null ? 'Загрузка аналитики...' : 'Недостаточно данных для формирования отчетов'}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {showDeleteConfirm && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h3>Удалить бота?</h3>
            <p>
              Это удалит бота и все вопросы. Ответы пользователей сохранятся.
            </p>
            <div className="modal-actions">
              <button
                onClick={() => setShowDeleteConfirm(false)}
                className="btn-secondary"
              >
                Отмена
              </button>
              <button
                onClick={handleDeleteBot}
                className="btn-danger"
              >
                Удалить
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default TelegramBot;
