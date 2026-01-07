import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import './ExpertSelection.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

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

  // Sorting and filtering state
  const [sortBy, setSortBy] = useState(null); // null (default), 'priority', 'priority-desc'
  const [selectedNiches, setSelectedNiches] = useState([]);
  const [showNicheFilter, setShowNicheFilter] = useState(false);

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

  // Handle reset to default sorting
  const handleResetSort = () => {
    setSortBy(null);
    setSelectedNiches([]);
    setShowNicheFilter(false);
  };

  const handleNicheClick = () => {
    // Toggle niche filter popup
    setShowNicheFilter(!showNicheFilter);
  };

  const handlePriorityClick = () => {
    // Cycle: null → priority (↓) → priority-desc (↑) → null
    setShowNicheFilter(false);
    if (sortBy === null) {
      setSortBy('priority');
    } else if (sortBy === 'priority') {
      setSortBy('priority-desc');
    } else {
      setSortBy(null);
    }
  };

  // Get unique niches from all experts
  const getUniqueNiches = () => {
    const niches = experts
      .map(expert => expert.niche)
      .filter(niche => niche && niche.trim() !== '');
    return [...new Set(niches)].sort();
  };

  // Toggle niche selection
  const toggleNiche = (niche) => {
    setSelectedNiches(prev =>
      prev.includes(niche)
        ? prev.filter(n => n !== niche)
        : [...prev, niche]
    );
  };

  // Get filtered and sorted experts
  const getFilteredAndSortedExperts = () => {
    let result = [...experts];

    // Apply niche filter
    if (selectedNiches.length > 0) {
      result = result.filter(expert =>
        selectedNiches.includes(expert.niche)
      );
    }

    // Apply sorting
    if (sortBy === 'priority') {
      // Ascending: Высокий → Средний → Низкий
      const priorityOrder = { 'Высокий': 1, 'Средний': 2, 'Низкий': 3 };
      result.sort((a, b) => {
        const priorityA = priorityOrder[a.priority] || 999;
        const priorityB = priorityOrder[b.priority] || 999;
        return priorityA - priorityB;
      });
    } else if (sortBy === 'priority-desc') {
      // Descending: Низкий → Средний → Высокий
      const priorityOrder = { 'Высокий': 3, 'Средний': 2, 'Низкий': 1 };
      result.sort((a, b) => {
        const priorityA = priorityOrder[a.priority] || 0;
        const priorityB = priorityOrder[b.priority] || 0;
        return priorityA - priorityB;
      });
    }

    return result;
  };

  const displayedExperts = getFilteredAndSortedExperts();

  return (
    <div className="expert-selection-container">
      <div className="expert-selection-header">
        <h2>👤 Подбор Эксперта</h2>
        <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
          <button
            className="expert-reset-sort-button"
            onClick={handleResetSort}
            title="Сбросить сортировку и фильтры"
            disabled={sortBy === null && selectedNiches.length === 0}
          >
            ↻
          </button>
          <button
            className="expert-offers-library-button"
            onClick={() => navigate('/offers')}
            title="Коллекция офферов"
          >
            💼 Коллекция офферов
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
                  <th className="expert-table-header">
                    Имя
                  </th>
                  <th
                    className="expert-table-header expert-table-header-clickable"
                    onClick={handleNicheClick}
                    style={{ position: 'relative' }}
                    title="Фильтровать по нише"
                  >
                    Ниша {selectedNiches.length > 0 && `(${selectedNiches.length})`}
                  </th>
                  <th
                    className="expert-table-header expert-table-header-clickable"
                    onClick={handlePriorityClick}
                    title="Сортировать по приоритету (клик для переключения)"
                  >
                    Приоритет {sortBy === 'priority' ? '↓' : sortBy === 'priority-desc' ? '↑' : ''}
                  </th>
                  <th className="expert-table-header">Описание</th>
                  <th className="expert-table-header expert-table-actions">Действия</th>
                </tr>
              </thead>
              <tbody>
                {displayedExperts.map((expert) => (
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

      {/* Niche Filter Popup */}
      {showNicheFilter && (
        <div className="expert-filter-overlay" onClick={() => setShowNicheFilter(false)}>
          <div className="expert-filter-popup" onClick={(e) => e.stopPropagation()}>
            <div className="expert-filter-header">
              <h4>Фильтр по нише</h4>
              <button className="expert-filter-close" onClick={() => setShowNicheFilter(false)}>×</button>
            </div>
            <div className="expert-filter-content">
              {getUniqueNiches().length === 0 ? (
                <p className="expert-filter-empty">Нет доступных ниш</p>
              ) : (
                <>
                  <div className="expert-filter-actions">
                    <button
                      className="expert-filter-action-btn"
                      onClick={() => setSelectedNiches(getUniqueNiches())}
                    >
                      Выбрать все
                    </button>
                    <button
                      className="expert-filter-action-btn"
                      onClick={() => setSelectedNiches([])}
                    >
                      Сбросить
                    </button>
                  </div>
                  <div className="expert-filter-list">
                    {getUniqueNiches().map(niche => (
                      <label key={niche} className="expert-filter-checkbox-label">
                        <input
                          type="checkbox"
                          checked={selectedNiches.includes(niche)}
                          onChange={() => toggleNiche(niche)}
                        />
                        <span>{niche}</span>
                      </label>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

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
