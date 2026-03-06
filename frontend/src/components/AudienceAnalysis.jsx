import React, { useState, useEffect, useCallback } from 'react';
import { audienceAPI } from '../api/audienceAPI';
import ConfirmModal from './ConfirmModal';
import './AudienceAnalysis.css';

const SECTION_CONFIG = [
  { num: '1', key: 'portrait', icon: '👤', label: 'Портрет аудитории', color: '#007aff', bg: 'rgba(0,122,255,0.06)' },
  { num: '2', key: 'patterns', icon: '🔍', label: 'Ключевые паттерны', color: '#f59e0b', bg: 'rgba(245,158,11,0.06)' },
  { num: '3', key: 'segments', icon: '📊', label: 'Сегменты', color: '#a855f7', bg: 'rgba(168,85,247,0.06)' },
  { num: '4', key: 'recommendations', icon: '💡', label: 'Рекомендации', color: '#30d158', bg: 'rgba(48,209,88,0.06)' },
];

function parseReport(text) {
  if (!text) return [];
  const sectionRegex = /^(\d)\.\s+(.+)/m;
  const lines = text.split('\n');
  const sections = [];
  let current = null;

  for (const line of lines) {
    const match = line.match(sectionRegex);
    if (match) {
      if (current) sections.push(current);
      const num = match[1];
      const cfg = SECTION_CONFIG.find(s => s.num === num);
      current = {
        title: match[2].replace(/\*\*/g, '').trim(),
        icon: cfg?.icon || '📋',
        color: cfg?.color || '#007aff',
        bg: cfg?.bg || 'rgba(0,122,255,0.06)',
        content: '',
      };
    } else if (current) {
      current.content += (current.content ? '\n' : '') + line;
    }
  }
  if (current) sections.push(current);

  // Fallback: if no sections detected, show entire text as single card
  if (sections.length === 0) {
    sections.push({
      title: 'Результаты анализа',
      icon: '📋',
      color: '#007aff',
      bg: 'rgba(0,122,255,0.06)',
      content: text,
    });
  }
  return sections;
}

function renderFormattedText(text, accentColor) {
  if (!text) return null;
  const lines = text.split('\n');
  const elements = [];
  let bulletGroup = [];
  let key = 0;

  const flushBullets = () => {
    if (bulletGroup.length > 0) {
      elements.push(
        <ul key={key++} className="report-bullets" style={{ '--section-accent': accentColor }}>
          {bulletGroup.map((b, i) => <li key={i}>{renderInline(b)}</li>)}
        </ul>
      );
      bulletGroup = [];
    }
  };

  const renderInline = (str) => {
    // Bold: **text**
    const parts = str.split(/(\*\*[^*]+\*\*)/g);
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={i}>{part.slice(2, -2)}</strong>;
      }
      return part;
    });
  };

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) {
      flushBullets();
      continue;
    }

    // Sub-header: ### Title or **Title:**
    if (trimmed.startsWith('### ')) {
      flushBullets();
      elements.push(<h4 key={key++} className="report-subheader">{trimmed.slice(4)}</h4>);
      continue;
    }
    if (/^\*\*[^*]+:\*\*$/.test(trimmed)) {
      flushBullets();
      elements.push(<h4 key={key++} className="report-subheader">{trimmed.replace(/\*\*/g, '')}</h4>);
      continue;
    }

    // Bullet point
    const bulletMatch = trimmed.match(/^[-*•]\s+(.+)/);
    if (bulletMatch) {
      bulletGroup.push(bulletMatch[1]);
      continue;
    }

    // Regular paragraph
    flushBullets();
    elements.push(<p key={key++} className="report-paragraph">{renderInline(trimmed)}</p>);
  }
  flushBullets();
  return elements;
}

function AudienceAnalysis() {
  const [subscribers, setSubscribers] = useState([]);
  const [template, setTemplate] = useState({ title: 'Анкета подписчика', questions: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Inline add subscriber
  const [adding, setAdding] = useState(false);
  const [newSub, setNewSub] = useState({ name: '', contact: '', notes: '' });

  // Edit subscriber
  const [editingId, setEditingId] = useState(null);
  const [editSub, setEditSub] = useState({ name: '', contact: '', notes: '' });

  // Template manual save
  const [templateDirty, setTemplateDirty] = useState(false);
  const [templateStatus, setTemplateStatus] = useState(''); // '' | 'saving' | 'saved'

  // Fullscreen fill view
  const [view, setView] = useState('list'); // 'list' | 'fill' | 'template'
  const [activeSub, setActiveSub] = useState(null);
  const [fillAnswers, setFillAnswers] = useState({});
  const [fillCallNotes, setFillCallNotes] = useState('');
  const [savingAnswers, setSavingAnswers] = useState(false);
  const [closing, setClosing] = useState(false);

  // Analysis
  const [analyzing, setAnalyzing] = useState(false);
  const [report, setReport] = useState(null);
  const [copied, setCopied] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState(null);

  // ---- Data loading ----
  const loadSubscribers = useCallback(async () => {
    try {
      const data = await audienceAPI.getSubscribers();
      setSubscribers(data);
    } catch (e) {
      console.error('Error loading subscribers:', e);
    }
  }, []);

  const loadTemplate = useCallback(async () => {
    try {
      const data = await audienceAPI.getTemplate();
      setTemplate(data);
    } catch (e) {
      if (e.response?.status !== 404) console.error('Error loading template:', e);
    }
  }, []);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      await Promise.all([loadSubscribers(), loadTemplate()]);
      setLoading(false);
    };
    load();
  }, [loadSubscribers, loadTemplate]);


  // ---- Subscribers CRUD ----
  const handleAddSubscriber = async () => {
    if (!newSub.name.trim()) return;
    setError(null);
    try {
      await audienceAPI.createSubscriber({
        name: newSub.name.trim(),
        contact: newSub.contact.trim() || null,
        notes: newSub.notes.trim() || null,
      });
      setNewSub({ name: '', contact: '', notes: '' });
      setAdding(false);
      await loadSubscribers();
    } catch (e) {
      setError('Ошибка при добавлении участника');
    }
  };

  const handleUpdateSubscriber = async (id) => {
    if (!editSub.name.trim()) return;
    setError(null);
    try {
      await audienceAPI.updateSubscriber(id, {
        name: editSub.name.trim(),
        contact: editSub.contact.trim() || null,
        notes: editSub.notes.trim() || null,
      });
      setEditingId(null);
      await loadSubscribers();
    } catch (e) {
      setError('Ошибка при обновлении');
    }
  };

  const handleDeleteSubscriber = (id, e) => {
    e.stopPropagation();
    setDeleteConfirm(id);
  };

  const confirmDeleteSubscriber = async () => {
    const id = deleteConfirm;
    setDeleteConfirm(null);
    try {
      await audienceAPI.deleteSubscriber(id);
      await loadSubscribers();
    } catch (e) {
      setError('Ошибка при удалении');
    }
  };

  const startEditing = (sub, e) => {
    e.stopPropagation();
    setEditingId(sub.id);
    setEditSub({ name: sub.name, contact: sub.contact || '', notes: sub.notes || '' });
  };

  // ---- Template with manual save ----
  const handleTemplateChange = useCallback((updater) => {
    setTemplate(prev => {
      const next = typeof updater === 'function' ? updater(prev) : updater;
      return next;
    });
    setTemplateDirty(true);
    setTemplateStatus('');
  }, []);

  const handleSaveTemplate = useCallback(async () => {
    setTemplateStatus('saving');
    try {
      const validQuestions = template.questions.filter(q => q.text.trim());
      await audienceAPI.saveTemplate({
        title: template.title,
        questions: validQuestions.map(q => ({ id: q.id, text: q.text.trim(), type: q.type })),
      });
      setTemplateDirty(false);
      setTemplateStatus('saved');
      setTimeout(() => setTemplateStatus(''), 2000);
    } catch (e) {
      setError('Ошибка сохранения шаблона');
      setTemplateStatus('');
    }
  }, [template]);

  const addQuestion = () => {
    handleTemplateChange(prev => ({
      ...prev,
      questions: [...prev.questions, { id: crypto.randomUUID(), text: '', type: 'text' }],
    }));
  };

  const updateQuestion = (id, text) => {
    handleTemplateChange(prev => ({
      ...prev,
      questions: prev.questions.map(q => q.id === id ? { ...q, text } : q),
    }));
  };

  const removeQuestion = (id) => {
    handleTemplateChange(prev => ({
      ...prev,
      questions: prev.questions.filter(q => q.id !== id),
    }));
  };

  const updateTemplateTitle = (title) => {
    handleTemplateChange(prev => ({ ...prev, title }));
  };

  // ---- Fullscreen fill view ----
  const openFillView = async (sub) => {
    if (editingId) return; // don't open fill if editing inline
    setActiveSub(sub);
    setFillAnswers({});
    setFillCallNotes('');
    setView('fill');
    setClosing(false);
    try {
      const existing = await audienceAPI.getAnswers(sub.id);
      setFillAnswers(existing.answers || {});
      setFillCallNotes(existing.call_notes || '');
    } catch (e) {
      // 404 is fine — no answers yet
    }
  };

  const closeFillView = () => {
    setClosing(true);
    setTimeout(() => {
      setView('list');
      setActiveSub(null);
      setClosing(false);
    }, 280);
  };

  const closeTemplateView = () => {
    setClosing(true);
    setTimeout(() => {
      setView('list');
      setClosing(false);
    }, 280);
  };

  const saveFillAnswers = async () => {
    if (!activeSub) return;
    setSavingAnswers(true);
    try {
      await audienceAPI.saveAnswers(activeSub.id, {
        answers: fillAnswers,
        call_notes: fillCallNotes || null,
      });
      closeFillView();
      await loadSubscribers();
    } catch (e) {
      setError('Ошибка сохранения ответов');
    } finally {
      setSavingAnswers(false);
    }
  };

  // Auto-resize textareas
  const handleTextareaInput = (e) => {
    e.target.style.height = 'auto';
    e.target.style.height = e.target.scrollHeight + 'px';
  };

  // ---- Analysis ----
  const filledCount = subscribers.filter(s => s.has_answers).length;

  const handleAnalyze = async () => {
    setAnalyzing(true);
    setError(null);
    setReport(null);
    try {
      const result = await audienceAPI.analyze();
      setReport(result);
    } catch (e) {
      const detail = e.response?.data?.detail;
      setError(detail || 'Ошибка анализа аудитории');
    } finally {
      setAnalyzing(false);
    }
  };

  const copyReport = () => {
    if (report?.report) {
      navigator.clipboard.writeText(report.report);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  // ---- Render ----
  if (loading) {
    return <div className="audience-page"><div className="audience-loading">Загрузка...</div></div>;
  }

  return (
    <div className="audience-page">
      {/* Header */}
      <div className="audience-header">
        <h1>Custdev</h1>
        <div className="header-right">
          <span className="analyze-count">
            {filledCount} {filledCount === 1 ? 'анкета' : filledCount < 5 ? 'анкеты' : 'анкет'}
          </span>
          <button className="btn-template" onClick={() => setView('template')}>
            {template.questions.length > 0 ? 'Шаблон анкеты' : 'Создать шаблон'}
          </button>
          <button className="btn-analyze" onClick={handleAnalyze} disabled={analyzing || filledCount === 0}>
            {analyzing ? 'Анализ...' : `Проверить аудиторию (${filledCount})`}
          </button>
        </div>
      </div>

      {error && <div className="audience-error">{error}</div>}

      {/* Participants Table */}
      <div className="section-label">Участники custdev</div>

      {subscribers.length === 0 && !adding ? (
        <div className="audience-empty">
          <div>Нет участников</div>
          <button className="btn-add-participant-empty" onClick={() => { setAdding(true); setEditingId(null); }}>
            + Добавить участника
          </button>
        </div>
      ) : (
        <table className="subscribers-table">
          <thead>
            <tr>
              <th>Имя</th>
              <th>Контакт</th>
              <th>Анкета</th>
              <th style={{ width: 100 }}>Действия</th>
            </tr>
          </thead>
          <tbody>
            {adding && (
              <tr className="inline-add-row">
                <td><input value={newSub.name} onChange={e => setNewSub(p => ({ ...p, name: e.target.value }))} placeholder="Имя" autoFocus onKeyDown={e => e.key === 'Enter' && handleAddSubscriber()} /></td>
                <td><input value={newSub.contact} onChange={e => setNewSub(p => ({ ...p, contact: e.target.value }))} placeholder="Контакт" onKeyDown={e => e.key === 'Enter' && handleAddSubscriber()} /></td>
                <td colSpan={2}>
                  <div className="row-actions">
                    <button className="btn-save-small" onClick={handleAddSubscriber}>OK</button>
                    <button className="btn-cancel-small" onClick={() => setAdding(false)}>Отмена</button>
                  </div>
                </td>
              </tr>
            )}
            {subscribers.map(sub => (
              editingId === sub.id ? (
                <tr key={sub.id} className="inline-add-row">
                  <td><input value={editSub.name} onChange={e => setEditSub(p => ({ ...p, name: e.target.value }))} onKeyDown={e => e.key === 'Enter' && handleUpdateSubscriber(sub.id)} /></td>
                  <td><input value={editSub.contact} onChange={e => setEditSub(p => ({ ...p, contact: e.target.value }))} onKeyDown={e => e.key === 'Enter' && handleUpdateSubscriber(sub.id)} /></td>
                  <td colSpan={2}>
                    <div className="row-actions">
                      <button className="btn-save-small" onClick={() => handleUpdateSubscriber(sub.id)}>OK</button>
                      <button className="btn-cancel-small" onClick={() => setEditingId(null)}>Отмена</button>
                    </div>
                  </td>
                </tr>
              ) : (
                <tr key={sub.id} onClick={() => openFillView(sub)}>
                  <td>{sub.name}</td>
                  <td>{sub.contact || '—'}</td>
                  <td>
                    <span className={`badge-filled ${sub.has_answers ? 'yes' : 'no'}`}>
                      {sub.has_answers ? 'Заполнена' : '—'}
                    </span>
                  </td>
                  <td>
                    <div className="row-actions">
                      <button className="btn-icon" title="Редактировать" onClick={(e) => startEditing(sub, e)}>&#9998;</button>
                      <button className="btn-icon delete" title="Удалить" onClick={(e) => handleDeleteSubscriber(sub.id, e)}>&#10005;</button>
                    </div>
                  </td>
                </tr>
              )
            ))}
            <tr className="add-participant-row">
              <td colSpan={5}>
                <button className="btn-add-participant" onClick={() => { setAdding(true); setEditingId(null); }}>
                  + Добавить участника
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      )}

      {/* Report */}
      {report && (() => {
        const sections = parseReport(report.report);
        return (
          <div className="report-block">
            <div className="report-summary-header">
              <div className="report-summary-left">
                <span className="report-summary-icon">📊</span>
                <div>
                  <h3 className="report-summary-title">Отчёт по аудитории</h3>
                  <span className="report-summary-count">{report.subscribers_analyzed} {report.subscribers_analyzed === 1 ? 'участник' : report.subscribers_analyzed < 5 ? 'участника' : 'участников'} проанализировано</span>
                </div>
              </div>
              <button className={`btn-copy ${copied ? 'copied' : ''}`} onClick={copyReport}>
                {copied ? '✓ Скопировано' : 'Скопировать'}
              </button>
            </div>
            <div className={`report-sections-grid ${sections.length === 1 ? 'single' : ''}`}>
              {sections.map((section, i) => (
                <div
                  key={i}
                  className="report-section-card"
                  style={{
                    '--section-accent': section.color,
                    '--section-bg': section.bg,
                    animationDelay: `${i * 80}ms`,
                  }}
                >
                  <div className="report-section-header">
                    <span className="report-section-icon">{section.icon}</span>
                    <h4 className="report-section-title" style={{ color: section.color }}>{section.title}</h4>
                  </div>
                  <div className="report-section-content">
                    {renderFormattedText(section.content, section.color)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        );
      })()}

      {/* Fullscreen Fill View */}
      {view === 'fill' && activeSub && (
        <div className={`fill-overlay ${closing ? 'closing' : ''}`}>
          <div className="fill-container fill-container--wide">
            <button className="fill-back-btn" onClick={closeFillView}>
              &#8592; Назад
            </button>

            <h2 className="fill-title">Анкета: {activeSub.name}</h2>
            <div className="fill-subtitle">{template.title}</div>

            {template.questions.length === 0 ? (
              <div className="fill-empty">
                Шаблон анкеты пуст. Добавьте вопросы в шаблон анкеты.
              </div>
            ) : (
              <>
                <div className="fill-questions">
                  {template.questions.map(q => (
                    <div key={q.id} className="fill-question-card">
                      <label className="fill-question-label">{q.text}</label>
                      <textarea
                        value={fillAnswers[q.id] || ''}
                        onChange={e => setFillAnswers(prev => ({ ...prev, [q.id]: e.target.value }))}
                        onInput={handleTextareaInput}
                        placeholder="Ответ..."
                        rows={1}
                      />
                    </div>
                  ))}
                </div>

                <div className="fill-call-notes">
                  <div className="fill-call-notes-label">Заметки по созвону</div>
                  <textarea
                    value={fillCallNotes}
                    onChange={e => setFillCallNotes(e.target.value)}
                    onInput={handleTextareaInput}
                    placeholder="Дополнительные заметки..."
                    rows={3}
                  />
                </div>

                <div className="fill-actions">
                  <button className="btn-fill-save" onClick={saveFillAnswers} disabled={savingAnswers}>
                    {savingAnswers ? 'Сохранение...' : 'Сохранить'}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Fullscreen Template View */}
      {view === 'template' && (
        <div className={`fill-overlay ${closing ? 'closing' : ''}`}>
          <div className="fill-container">
            <div className="template-top-bar">
              <button className="fill-back-btn" onClick={closeTemplateView}>
                &#8592; Назад
              </button>
              <div className="template-top-bar-right">
                <span className={`template-status ${templateStatus}`}>
                  {templateStatus === 'saving' ? 'Сохранение...' : templateStatus === 'saved' ? 'Сохранено ✓' : ''}
                </span>
                <button
                  className="btn-template-save"
                  onClick={handleSaveTemplate}
                  disabled={!templateDirty || templateStatus === 'saving'}
                >
                  {templateStatus === 'saving' ? 'Сохранение...' : 'Сохранить'}
                </button>
              </div>
            </div>

            <input
              className="template-title-input template-title-input--fullscreen"
              value={template.title}
              onChange={e => updateTemplateTitle(e.target.value)}
              placeholder="Название анкеты"
            />

            <div className="questions-list">
              {template.questions.map((q, i) => (
                <div key={q.id} className="question-item">
                  <span className="question-number">{i + 1}</span>
                  <input
                    className="question-input"
                    value={q.text}
                    onChange={e => updateQuestion(q.id, e.target.value)}
                    placeholder="Введите вопрос..."
                  />
                  <button className="btn-remove-question" onClick={() => removeQuestion(q.id)} title="Удалить вопрос">&times;</button>
                </div>
              ))}
            </div>

            <button className="btn-add-question" onClick={addQuestion}>+ Добавить вопрос</button>
          </div>
        </div>
      )}
      <ConfirmModal
        open={deleteConfirm !== null}
        title="Удаление участника"
        message="Удалить участника и все его ответы?"
        confirmText="Удалить"
        danger
        onConfirm={confirmDeleteSubscriber}
        onCancel={() => setDeleteConfirm(null)}
      />
    </div>
  );
}

export default AudienceAnalysis;
