import React, { useState, useEffect } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Cell } from 'recharts';
import telegramBotAPI from '../api/telegramBot';
import './TelegramBot.css';

const TelegramBot = () => {
  const [bot, setBot] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [botStatus, setBotStatus] = useState(null);
  const [responses, setResponses] = useState([]);
  const [stats, setStats] = useState(null);
  const [distribution, setDistribution] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('config'); // config, responses, charts

  // Form states
  const [botName, setBotName] = useState('');
  const [botToken, setBotToken] = useState('');
  const [editingQuestion, setEditingQuestion] = useState(null);
  const [newQuestion, setNewQuestion] = useState({
    question_text: '',
    question_order: 0,
    options: [{ option_text: '', option_order: 0 }]
  });

  useEffect(() => {
    loadBotData();
  }, []);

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
      } catch (err) {
        if (err.response?.status !== 404) {
          throw err;
        }
        // Bot not configured yet
        setBot(null);
        setQuestions([]);
      }

      // Load bot status
      try {
        const status = await telegramBotAPI.getBotStatus();
        setBotStatus(status);
      } catch (err) {
        console.error('Error loading bot status:', err);
      }

      // Load responses if bot exists
      if (loadedBot) {
        try {
          const responsesData = await telegramBotAPI.getResponses(0, 50);
          setResponses(responsesData.responses || []);

          const statsData = await telegramBotAPI.getResponseStats();
          setStats(statsData);
        } catch (err) {
          console.error('Error loading responses:', err);
        }
      }

    } catch (err) {
      console.error('Error loading bot data:', err);
      setError(err.response?.data?.detail || 'Ошибка загрузки данных');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateBot = async (e) => {
    e.preventDefault();
    try {
      setLoading(true);
      setError(null);

      if (questions.length === 0) {
        setError('Добавьте хотя бы один вопрос');
        return;
      }

      const botData = {
        name: botName,
        bot_token: botToken,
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
      alert('Бот успешно создан!');
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка создания бота');
    } finally {
      setLoading(false);
    }
  };

  const handleStartBot = async () => {
    try {
      setLoading(true);
      setError(null);
      await telegramBotAPI.startBot();
      await loadBotData();
      alert('Бот запущен!');
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка запуска бота');
    } finally {
      setLoading(false);
    }
  };

  const handleStopBot = async () => {
    try {
      setLoading(true);
      setError(null);
      await telegramBotAPI.stopBot();
      await loadBotData();
      alert('Бот остановлен!');
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка остановки бота');
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteBot = async () => {
    if (!confirm('Вы уверены? Это удалит бота и все вопросы (ответы пользователей сохранятся).')) {
      return;
    }

    try {
      setLoading(true);
      setError(null);
      await telegramBotAPI.deleteBot();
      await loadBotData();
      setBotName('');
      setBotToken('');
      setQuestions([]);
      alert('Бот удален!');
    } catch (err) {
      setError(err.response?.data?.detail || 'Ошибка удаления бота');
    } finally {
      setLoading(false);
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
      console.error('Error loading chart data:', err);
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

  if (loading && !bot) {
    return <div className="telegram-bot-container"><div className="loading">Загрузка...</div></div>;
  }

  return (
    <div className="telegram-bot-container">
      <div className="telegram-bot-header">
        <h1>🤖 Telegram Бот-опросник</h1>
        <p className="subtitle">Создавайте опросники для Telegram и собирайте ответы</p>
      </div>

      {error && (
        <div className="error-message">
          {error}
          <button onClick={() => setError(null)} className="error-close">×</button>
        </div>
      )}

      {!bot ? (
        /* Create Bot Form */
        <div className="bot-create-section">
          <div className="info-card">
            <h3>Создание бота</h3>
            <ol>
              <li>Создайте бота через @BotFather в Telegram</li>
              <li>Получите токен бота</li>
              <li>Введите токен и настройте вопросы ниже</li>
              <li>Нажмите "Создать бота"</li>
            </ol>
          </div>

          <form onSubmit={handleCreateBot} className="bot-form" autoComplete="new-password">

            <div className="form-group">
              <label>Название бота</label>
              <input
                type="text"
                value={botName}
                onChange={(e) => setBotName(e.target.value)}
                placeholder="Мой опросник"
                autoComplete="off"
                required
              />
            </div>

            <div className="form-group">
              <label>Bot Token (от @BotFather)</label>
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
              <small>Токен будет зашифрован перед сохранением</small>
            </div>

            <div className="questions-section">
              <div className="section-header">
                <h3>Вопросы опросника</h3>
                <button type="button" onClick={addQuestion} className="btn-add">
                  + Добавить вопрос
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
                      placeholder="Введите текст вопроса"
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
                      + Добавить вариант
                    </button>
                  </div>
                </div>
              ))}

              {questions.length === 0 && (
                <div className="empty-state">
                  Нажмите "Добавить вопрос" чтобы создать первый вопрос
                </div>
              )}
            </div>

            <button type="submit" className="btn-primary btn-large" disabled={loading}>
              {loading ? 'Создание...' : 'Создать бота'}
            </button>
          </form>
        </div>
      ) : (
        /* Bot Management */
        <div className="bot-management">
          <div className="status-card">
            <div className="status-header">
              <div>
                <h3>{bot.name}</h3>
                <div className="status-badge">
                  {botStatus?.status === 'running' && <span className="badge badge-success">● Работает</span>}
                  {botStatus?.status === 'stopped' && <span className="badge badge-warning">○ Остановлен</span>}
                  {botStatus?.status === 'error' && <span className="badge badge-error">✕ Ошибка</span>}
                </div>
              </div>
              <div className="status-actions">
                {botStatus?.status !== 'running' && (
                  <button onClick={handleStartBot} className="btn-success" disabled={loading}>
                    ▶ Запустить
                  </button>
                )}
                {botStatus?.status === 'running' && (
                  <button onClick={handleStopBot} className="btn-warning" disabled={loading}>
                    ⏸ Остановить
                  </button>
                )}
                {botStatus?.status !== 'running' && (
                  <button onClick={handleDeleteBot} className="btn-danger" disabled={loading}>
                    🗑 Удалить
                  </button>
                )}
              </div>
            </div>
            {botStatus?.error_message && (
              <div className="error-details">{botStatus.error_message}</div>
            )}
          </div>

          <div className="tabs">
            <button
              className={`tab ${activeTab === 'config' ? 'active' : ''}`}
              onClick={() => setActiveTab('config')}
            >
              Конфигурация
            </button>
            <button
              className={`tab ${activeTab === 'responses' ? 'active' : ''}`}
              onClick={() => setActiveTab('responses')}
            >
              Ответы ({stats?.total_responses || 0})
            </button>
            <button
              className={`tab ${activeTab === 'charts' ? 'active' : ''}`}
              onClick={() => {
                setActiveTab('charts');
                loadChartData();
              }}
            >
              📊 Графики
            </button>
          </div>

          {activeTab === 'config' && (
            <div className="config-tab">
              <div className="questions-list">
                <h3>Вопросы ({questions.length})</h3>
                {botStatus?.status !== 'running' && (
                  <p className="info-text">Чтобы редактировать вопросы, остановите бота</p>
                )}
                {questions.map((question, index) => (
                  <div key={question.id} className="question-display">
                    <div className="question-display-header">
                      <span className="question-number">Вопрос {index + 1}</span>
                    </div>
                    <div className="question-text">{question.question_text}</div>
                    <div className="options-list">
                      {question.options.map((option, oIdx) => (
                        <div key={oIdx} className="option-display">
                          {oIdx + 1}. {option.option_text}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {activeTab === 'responses' && (
            <div className="responses-tab">
              <div className="responses-header">
                <h3>Ответы пользователей</h3>
                <button onClick={handleExportCSV} className="btn-secondary">
                  📥 Экспорт CSV
                </button>
              </div>

              {stats && (
                <div className="stats-cards">
                  <div className="stat-card">
                    <div className="stat-value">{stats.total_responses}</div>
                    <div className="stat-label">Всего ответов</div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-value">{stats.completed_responses}</div>
                    <div className="stat-label">Завершено</div>
                  </div>
                  <div className="stat-card">
                    <div className="stat-value">{stats.completion_rate.toFixed(1)}%</div>
                    <div className="stat-label">Процент завершения</div>
                  </div>
                </div>
              )}

              <div className="responses-table">
                {responses.length > 0 ? (
                  <table>
                    <thead>
                      <tr>
                        <th>Пользователь</th>
                        <th>Имя</th>
                        <th>Дата</th>
                        <th>Ответы</th>
                      </tr>
                    </thead>
                    <tbody>
                      {responses.map((response) => (
                        <tr key={response.id}>
                          <td>@{response.telegram_username || response.telegram_user_id}</td>
                          <td>{response.telegram_first_name} {response.telegram_last_name}</td>
                          <td>{new Date(response.completed_at).toLocaleString('ru-RU')}</td>
                          <td>
                            <details>
                              <summary>Показать ответы</summary>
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
                  <div className="empty-state">Пока нет ответов</div>
                )}
              </div>
            </div>
          )}

          {activeTab === 'charts' && (
            <div className="charts-tab">
              <div className="charts-header">
                <h3>Распределение ответов</h3>
              </div>

              {distribution && distribution.questions && distribution.questions.length > 0 ? (
                <div className="charts-container">
                  {distribution.questions.map((questionData, index) => {
                    const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884D8', '#82CA9D', '#FFC658'];

                    return (
                      <div key={questionData.question_key} className="chart-card">
                        <h4>Вопрос {questionData.question_index + 1}</h4>
                        <p className="chart-question-text">{questionData.question_text}</p>
                        <p className="chart-info">Всего ответов: {questionData.total_responses}</p>

                        <ResponsiveContainer width="100%" height={220}>
                          <BarChart data={questionData.answers} margin={{ top: 10, right: 10, left: 10, bottom: 50 }}>
                            <CartesianGrid strokeDasharray="3 3" />
                            <XAxis
                              dataKey="answer"
                              angle={-45}
                              textAnchor="end"
                              height={70}
                              tick={{ fontSize: 12 }}
                            />
                            <YAxis tick={{ fontSize: 12 }} />
                            <Tooltip
                              formatter={(value, name) => {
                                if (name === 'count') return [value, 'Количество'];
                                return [value, name];
                              }}
                              labelFormatter={(label) => `Ответ: ${label}`}
                            />
                            <Bar dataKey="count" name="count">
                              {questionData.answers.map((entry, index) => (
                                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                              ))}
                            </Bar>
                          </BarChart>
                        </ResponsiveContainer>

                        <div className="answer-stats">
                          {questionData.answers.map((answer, idx) => (
                            <div key={idx} className="stat-item">
                              <span className="stat-label" style={{ color: COLORS[idx % COLORS.length] }}>
                                ● {answer.answer}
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
                  {distribution === null ? 'Загрузка графиков...' : 'Нет данных для отображения графиков'}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default TelegramBot;
