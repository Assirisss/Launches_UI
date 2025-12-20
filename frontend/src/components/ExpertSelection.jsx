import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import './ExpertSelection.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function ExpertSelection() {
  const navigate = useNavigate();
  const [experts, setExperts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showAddModal, setShowAddModal] = useState(false);
  const [editingExpert, setEditingExpert] = useState(null);
  const [formData, setFormData] = useState({ 
    name: '', 
    description: '', 
    telegram: '', 
    youtube: '', 
    niche: '', 
    priority: '' 
  });

  // Load experts on component mount
  useEffect(() => {
    loadExperts();
  }, []);

  const loadExperts = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts`);
      setExperts(response.data || []);
    } catch (err) {
      console.error('Error loading experts:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки экспертов';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleAddExpert = () => {
    setFormData({ 
      name: '', 
      description: '', 
      telegram: '', 
      youtube: '', 
      niche: '', 
      priority: '' 
    });
    setEditingExpert(null);
    setShowAddModal(true);
  };

  const handleEditExpert = (expert) => {
    setFormData({ 
      name: expert.name || '', 
      description: expert.description || '',
      telegram: expert.telegram || '',
      youtube: expert.youtube || '',
      niche: expert.niche || '',
      priority: expert.priority || ''
    });
    setEditingExpert(expert);
    setShowAddModal(true);
  };

  const handleDeleteExpert = async (expertId) => {
    if (!window.confirm('Вы уверены, что хотите удалить этого эксперта?')) {
      return;
    }

    try {
      await axios.delete(`${API_BASE_URL}/api/v1/experts/${expertId}`);
      // Reload experts after deletion
      await loadExperts();
    } catch (err) {
      console.error('Error deleting expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка удаления эксперта';
      setError(errorMsg);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!formData.name.trim()) {
      setError('Имя эксперта обязательно');
      return;
    }

    try {
      const expertData = {
        name: formData.name.trim(),
        description: formData.description.trim() || null,
        telegram: formData.telegram.trim() || null,
        youtube: formData.youtube.trim() || null,
        niche: formData.niche.trim() || null,
        priority: formData.priority || null,
      };

      if (editingExpert) {
        // Update existing expert
        await axios.put(`${API_BASE_URL}/api/v1/experts/${editingExpert.id}`, expertData);
      } else {
        // Create new expert
        await axios.post(`${API_BASE_URL}/api/v1/experts`, expertData);
      }
      
      setShowAddModal(false);
      setFormData({ 
        name: '', 
        description: '', 
        telegram: '', 
        youtube: '', 
        niche: '', 
        priority: '' 
      });
      setEditingExpert(null);
      await loadExperts();
    } catch (err) {
      console.error('Error saving expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка сохранения эксперта';
      setError(errorMsg);
    }
  };

  const handleCancel = () => {
    setShowAddModal(false);
    setFormData({ 
      name: '', 
      description: '', 
      telegram: '', 
      youtube: '', 
      niche: '', 
      priority: '' 
    });
    setEditingExpert(null);
    setError(null);
  };

  const handleRowClick = (expertId, e) => {
    // Don't navigate if clicking on action buttons
    if (e.target.closest('.expert-action-button') || e.target.closest('.expert-table-actions-cell')) {
      return;
    }
    navigate(`/expert-selection/${expertId}`);
  };

  return (
    <div className="expert-selection-container">
      <div className="expert-selection-header">
        <h2>👤 Подбор Эксперта</h2>
        <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
          <button 
            className="expert-offers-library-button"
            onClick={() => navigate('/library/offers')}
            title="Библиотека книг по офферам"
          >
            📚 Библиотека книг по офферам
          </button>
          <button 
            className="expert-add-button"
            onClick={handleAddExpert}
          >
            + Добавить эксперта
          </button>
        </div>
      </div>

      <div className="expert-selection-content">
        {error && !showAddModal && (
          <div className="expert-error-message">
            {error}
          </div>
        )}

        {loading && experts.length === 0 ? (
          <div className="expert-loading">
            Загрузка экспертов...
          </div>
        ) : experts.length === 0 ? (
          <div className="expert-empty-state">
            <p>Эксперты не добавлены</p>
            <p className="expert-empty-hint">Нажмите "Добавить эксперта" чтобы начать</p>
          </div>
        ) : (
          <div className="expert-table-wrapper">
            <table className="expert-table">
              <thead>
                <tr>
                  <th className="expert-table-header">Имя</th>
                  <th className="expert-table-header">Ниша</th>
                  <th className="expert-table-header">Приоритет</th>
                  <th className="expert-table-header">Описание</th>
                  <th className="expert-table-header expert-table-actions">Действия</th>
                </tr>
              </thead>
              <tbody>
                {experts.map((expert) => (
                  <tr 
                    key={expert.id} 
                    className="expert-table-row expert-table-row-clickable"
                    onClick={(e) => handleRowClick(expert.id, e)}
                  >
                    <td className="expert-table-cell expert-table-name">
                      {expert.name}
                    </td>
                    <td className="expert-table-cell">
                      {expert.niche || <span className="expert-empty-text">—</span>}
                    </td>
                    <td className="expert-table-cell">
                      {expert.priority ? (
                        <span 
                          className="expert-priority-badge"
                          data-priority={expert.priority === 'Низкий' ? 'low' : expert.priority === 'Средний' ? 'medium' : 'high'}
                        >
                          {expert.priority}
                        </span>
                      ) : (
                        <span className="expert-empty-text">—</span>
                      )}
                    </td>
                    <td className="expert-table-cell expert-table-description">
                      {expert.description || <span className="expert-empty-text">—</span>}
                    </td>
                    <td className="expert-table-cell expert-table-actions-cell" onClick={(e) => e.stopPropagation()}>
                      <button
                        className="expert-action-button expert-delete-button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeleteExpert(expert.id);
                        }}
                        title="Удалить"
                      >
                        🗑️
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add/Edit Modal */}
      {showAddModal && (
        <div className="expert-modal-overlay" onClick={handleCancel}>
          <div className="expert-modal" onClick={(e) => e.stopPropagation()}>
            <div className="expert-modal-header">
              <h3>{editingExpert ? 'Редактировать эксперта' : 'Добавить эксперта'}</h3>
              <button className="expert-modal-close" onClick={handleCancel}>×</button>
            </div>
            
            <form onSubmit={handleSubmit} className="expert-modal-form">
              {error && showAddModal && (
                <div className="expert-error-message">
                  {error}
                </div>
              )}
              
              <div className="expert-form-group">
                <label htmlFor="expert-name">Имя *</label>
                <input
                  id="expert-name"
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  placeholder="Введите имя эксперта"
                  required
                  autoFocus
                />
              </div>

              <div className="expert-form-group">
                <label htmlFor="expert-description">Описание</label>
                <textarea
                  id="expert-description"
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                  placeholder="Введите описание эксперта (необязательно)"
                  rows="4"
                />
              </div>

              <div className="expert-form-group">
                <label htmlFor="expert-niche">Ниша</label>
                <input
                  id="expert-niche"
                  type="text"
                  value={formData.niche}
                  onChange={(e) => setFormData({ ...formData, niche: e.target.value })}
                  placeholder="Введите нишу эксперта (необязательно)"
                />
              </div>

              <div className="expert-form-group">
                <label htmlFor="expert-priority">Приоритет</label>
                <select
                  id="expert-priority"
                  value={formData.priority}
                  onChange={(e) => setFormData({ ...formData, priority: e.target.value })}
                >
                  <option value="">Не выбран</option>
                  <option value="Низкий">Низкий</option>
                  <option value="Средний">Средний</option>
                  <option value="Высокий">Высокий</option>
                </select>
              </div>

              <div className="expert-form-group">
                <label htmlFor="expert-telegram">Telegram</label>
                <input
                  id="expert-telegram"
                  type="text"
                  value={formData.telegram}
                  onChange={(e) => setFormData({ ...formData, telegram: e.target.value })}
                  placeholder="@username или ссылка (необязательно)"
                />
              </div>

              <div className="expert-form-group">
                <label htmlFor="expert-youtube">YouTube</label>
                <input
                  id="expert-youtube"
                  type="url"
                  value={formData.youtube}
                  onChange={(e) => setFormData({ ...formData, youtube: e.target.value })}
                  placeholder="https://youtube.com/... (необязательно)"
                />
              </div>

              <div className="expert-modal-actions">
                <button type="button" className="expert-cancel-button" onClick={handleCancel}>
                  Отмена
                </button>
                <button type="submit" className="expert-save-button">
                  {editingExpert ? 'Сохранить' : 'Добавить'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default ExpertSelection;
