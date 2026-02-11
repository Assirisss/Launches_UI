import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { presentationsAPI } from '../api/presentations';
import { authAPI } from '../api/auth';
import './PresentationBuilder.css';

function PresentationList() {
  const navigate = useNavigate();
  const [presentations, setPresentations] = useState([]);
  const [sharedPresentations, setSharedPresentations] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showTemplates, setShowTemplates] = useState(false);
  const [sharingId, setSharingId] = useState(null);

  const user = authAPI.getUser();
  const isAdmin = user?.role === 'admin' || user?.role === 'super_admin';

  useEffect(() => {
    loadPresentations();
  }, []);

  const loadPresentations = async () => {
    try {
      setLoading(true);
      const [ownData, sharedData] = await Promise.all([
        presentationsAPI.list(),
        presentationsAPI.listShared(),
      ]);
      setPresentations(ownData);
      // Filter out own presentations from shared list
      const ownIds = new Set(ownData.map(p => p.id));
      setSharedPresentations(sharedData.filter(p => !ownIds.has(p.id)));
    } catch (err) {
      console.error('Error loading presentations:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreate = async () => {
    try {
      const pres = await presentationsAPI.create();
      navigate(`/tools/presentations/${pres.id}`);
    } catch (err) {
      console.error('Error creating presentation:', err);
    }
  };

  const handleCreateFromTemplate = async (template) => {
    try {
      const pres = await presentationsAPI.create(template.title, template.slides_data);
      navigate(`/tools/presentations/${pres.id}`);
    } catch (err) {
      console.error('Error creating from template:', err);
    }
  };

  const handleDelete = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm('Удалить презентацию?')) return;
    try {
      await presentationsAPI.delete(id);
      setPresentations(prev => prev.filter(p => p.id !== id));
    } catch (err) {
      console.error('Error deleting presentation:', err);
    }
  };

  const handleToggleShare = async (id, currentShared, e) => {
    e.stopPropagation();
    if (sharingId) return;
    setSharingId(id);
    try {
      const updated = await presentationsAPI.toggleShare(id, !currentShared);
      setPresentations(prev => prev.map(p => p.id === id ? { ...p, is_shared: updated.is_shared } : p));
    } catch (err) {
      console.error('Error toggling share:', err);
    } finally {
      setSharingId(null);
    }
  };

  const handleShowTemplates = async () => {
    if (!showTemplates) {
      try {
        const data = await presentationsAPI.listTemplates();
        setTemplates(data);
      } catch (err) {
        console.error('Error loading templates:', err);
      }
    }
    setShowTemplates(!showTemplates);
  };

  const formatDate = (dateStr) => {
    const d = new Date(dateStr);
    return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', year: 'numeric' });
  };

  if (loading) {
    return <div className="pres-list-loading">Загрузка...</div>;
  }

  return (
    <div className="pres-list">
      <div className="pres-list-header">
        <h3>Мои презентации</h3>
        <div className="pres-list-actions">
          <button className="pres-btn pres-btn-secondary" onClick={handleShowTemplates}>
            {showTemplates ? 'Скрыть шаблоны' : 'Из шаблона'}
          </button>
          <button className="pres-btn pres-btn-primary" onClick={handleCreate}>
            + Новая презентация
          </button>
        </div>
      </div>

      {showTemplates && templates.length > 0 && (
        <div className="pres-templates-section">
          <h4>Шаблоны</h4>
          <div className="pres-grid">
            {templates.map(tmpl => (
              <div key={tmpl.id} className="pres-card pres-card-template" onClick={() => handleCreateFromTemplate(tmpl)}>
                <div className="pres-card-thumb">
                  {tmpl.thumbnail ? (
                    <img src={tmpl.thumbnail} alt={tmpl.title} />
                  ) : (
                    <div className="pres-card-thumb-placeholder">📋</div>
                  )}
                </div>
                <div className="pres-card-info">
                  <div className="pres-card-title">{tmpl.title}</div>
                  <div className="pres-card-date">Шаблон</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Shared presentations section */}
      {sharedPresentations.length > 0 && (
        <div className="pres-shared-section">
          <h4>Общие презентации</h4>
          <div className="pres-grid">
            {sharedPresentations.map(pres => (
              <div
                key={pres.id}
                className="pres-card pres-card-shared"
                onClick={() => navigate(`/tools/presentations/${pres.id}`)}
              >
                <div className="pres-card-thumb">
                  {pres.thumbnail ? (
                    <img src={pres.thumbnail} alt={pres.title} />
                  ) : (
                    <div className="pres-card-thumb-placeholder">📊</div>
                  )}
                </div>
                <div className="pres-card-info">
                  <div className="pres-card-title">{pres.title}</div>
                  <div className="pres-card-date">{formatDate(pres.updated_at)}</div>
                </div>
                <span className="pres-shared-badge">Общая</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {presentations.length === 0 ? (
        <div className="pres-list-empty">
          <div className="pres-list-empty-icon">📊</div>
          <p>У вас пока нет презентаций</p>
          <button className="pres-btn pres-btn-primary" onClick={handleCreate}>
            Создать первую презентацию
          </button>
        </div>
      ) : (
        <div className="pres-grid">
          {presentations.map(pres => (
            <div
              key={pres.id}
              className="pres-card"
              onClick={() => navigate(`/tools/presentations/${pres.id}`)}
            >
              <div className="pres-card-thumb">
                {pres.thumbnail ? (
                  <img src={pres.thumbnail} alt={pres.title} />
                ) : (
                  <div className="pres-card-thumb-placeholder">📊</div>
                )}
              </div>
              <div className="pres-card-info">
                <div className="pres-card-title">{pres.title}</div>
                <div className="pres-card-date">{formatDate(pres.updated_at)}</div>
              </div>
              {isAdmin && (
                <button
                  className={`pres-card-share ${pres.is_shared ? 'active' : ''}`}
                  onClick={(e) => handleToggleShare(pres.id, pres.is_shared, e)}
                  disabled={sharingId === pres.id}
                  title={pres.is_shared ? 'Убрать из общих' : 'Поделиться'}
                >
                  {pres.is_shared ? '🔗' : '🔒'}
                </button>
              )}
              <button
                className="pres-card-delete"
                onClick={(e) => handleDelete(pres.id, e)}
                title="Удалить"
              >
                &times;
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default PresentationList;
