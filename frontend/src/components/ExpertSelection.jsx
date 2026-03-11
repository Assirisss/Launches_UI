import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { foldersAPI } from '../api/folders';
import './ExpertSelection.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

// Module-level cache: survives SPA navigation, cleared on page reload
let _expertsCache = null;

function ExpertSelection() {
  const navigate = useNavigate();
  const [experts, setExperts] = useState([]);
  const [folders, setFolders] = useState([]);
  const [expandedFolders, setExpandedFolders] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showAddModal, setShowAddModal] = useState(false);
  const [editingExpert, setEditingExpert] = useState(null);
  const [showAddFolderModal, setShowAddFolderModal] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');
  const [draggedExpert, setDraggedExpert] = useState(null);
  const [dragOverFolder, setDragOverFolder] = useState(null);
  const [dragOverOutside, setDragOverOutside] = useState(false);
  const [confirmDialog, setConfirmDialog] = useState(null);
  const [selectMode, setSelectMode] = useState(false);
  const [selectedExperts, setSelectedExperts] = useState(new Set());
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

  // Load experts and folders on component mount
  useEffect(() => {
    if (_expertsCache) {
      setExperts(_expertsCache);
      // Background revalidation
      fetchExperts().then(data => {
        if (data) {
          setExperts(data);
          _expertsCache = data;
        }
      });
    } else {
      loadExperts();
    }
    loadFolders();
  }, []);

  const fetchExperts = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts/summary`);
      return response.data || [];
    } catch (err) {
      console.error('Error fetching experts:', err);
      return null;
    }
  };

  const loadExperts = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts/summary`);
      const data = response.data || [];
      setExperts(data);
      _expertsCache = data;
    } catch (err) {
      console.error('Error loading experts:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки экспертов';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const loadFolders = async () => {
    try {
      const foldersData = await foldersAPI.getFolders();
      setFolders(foldersData || []);
      // Auto-expand all folders on first load
      const expanded = {};
      foldersData.forEach(folder => {
        expanded[folder.id] = true;
      });
      setExpandedFolders(expanded);
    } catch (err) {
      console.error('Error loading folders:', err);
    }
  };

  const handleAddFolder = async () => {
    if (!newFolderName.trim()) {
      setError('Введите название папки');
      return;
    }

    try {
      await foldersAPI.createFolder(newFolderName.trim());
      setNewFolderName('');
      setShowAddFolderModal(false);
      await loadFolders();
    } catch (err) {
      console.error('Error creating folder:', err);
      setError('Ошибка создания папки');
    }
  };

  const handleDeleteFolder = (folderId) => {
    const folder = folders.find(f => f.id === folderId);
    setConfirmDialog({
      title: 'Удалить папку',
      message: `Удалить папку «${folder?.name || ''}»? Эксперты останутся без папки.`,
      confirmText: 'Удалить',
      cancelText: 'Отмена',
      onConfirm: async () => {
        setConfirmDialog(null);
        try {
          await foldersAPI.deleteFolder(folderId);
          await loadFolders();
          // Experts in deleted folder get folder_id=null (ON DELETE SET NULL)
          setExperts(prev => {
            const result = prev.map(e => e.folder_id === folderId ? { ...e, folder_id: null } : e);
            _expertsCache = result;
            return result;
          });
        } catch (err) {
          console.error('Error deleting folder:', err);
          setError('Ошибка удаления папки');
        }
      }
    });
  };

  const toggleFolder = (folderId) => {
    setExpandedFolders(prev => ({
      ...prev,
      [folderId]: !prev[folderId]
    }));
  };

  // Drag and drop handlers
  const handleDragStart = (expert) => {
    setDraggedExpert(expert);
  };

  const handleDragEnd = () => {
    setDraggedExpert(null);
    setDragOverFolder(null);
    setDragOverOutside(false);
  };

  const handleDragOver = (e, folderId = null, isOutside = false) => {
    e.preventDefault();
    if (folderId && dragOverFolder !== folderId) {
      setDragOverFolder(folderId);
      setDragOverOutside(false);
    } else if (isOutside && !folderId) {
      setDragOverFolder(null);
      setDragOverOutside(true);
    }
  };

  const handleDragLeave = (e, folderId, isOutside = false) => {
    // Only clear if leaving the container itself, not child elements
    if (e.currentTarget === e.target) {
      if (folderId) {
        setDragOverFolder(null);
      }
      if (isOutside) {
        setDragOverOutside(false);
      }
    }
  };

  const handleDropOnFolder = async (e, folderId) => {
    e.preventDefault();
    setDragOverFolder(null);
    if (!draggedExpert) return;

    const expertId = draggedExpert.id;
    setDraggedExpert(null);
    try {
      await foldersAPI.moveExpertToFolder(expertId, folderId);
      setExperts(prev => {
        const result = prev.map(e => e.id === expertId ? { ...e, folder_id: folderId } : e);
        _expertsCache = result;
        return result;
      });
    } catch (err) {
      console.error('Error moving expert to folder:', err);
      setError('Ошибка перемещения эксперта');
    }
  };

  const handleDropOutsideFolder = async (e) => {
    e.preventDefault();
    setDragOverFolder(null);
    setDragOverOutside(false);
    if (!draggedExpert) return;

    // Only move if expert is currently in a folder
    if (draggedExpert.folder_id !== null) {
      const expertId = draggedExpert.id;
      setDraggedExpert(null);
      try {
        await foldersAPI.moveExpertToFolder(expertId, null);
        setExperts(prev => {
          const result = prev.map(e => e.id === expertId ? { ...e, folder_id: null } : e);
          _expertsCache = result;
          return result;
        });
      } catch (err) {
        console.error('Error removing expert from folder:', err);
        setError('Ошибка удаления эксперта из папки');
      }
    }
  };

  const handleMoveExpertOut = async (expert) => {
    if (!expert.folder_id) return;

    try {
      await foldersAPI.moveExpertToFolder(expert.id, null);
      setExperts(prev => {
        const result = prev.map(e => e.id === expert.id ? { ...e, folder_id: null } : e);
        _expertsCache = result;
        return result;
      });
    } catch (err) {
      console.error('Error moving expert out of folder:', err);
      setError('Ошибка перемещения эксперта из папки');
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

  const handleDeleteExpert = (expertId) => {
    const expert = experts.find(e => e.id === expertId);
    setConfirmDialog({
      title: 'Удалить эксперта',
      message: `Вы уверены, что хотите удалить эксперта «${expert?.name || ''}»?`,
      confirmText: 'Удалить',
      cancelText: 'Отмена',
      onConfirm: async () => {
        setConfirmDialog(null);
        try {
          await axios.delete(`${API_BASE_URL}/api/v1/experts/${expertId}`);
          setExperts(prev => {
            const updated = prev.filter(e => e.id !== expertId);
            _expertsCache = updated;
            return updated;
          });
        } catch (err) {
          console.error('Error deleting expert:', err);
          const errorMsg = err.response?.data?.detail || err.message || 'Ошибка удаления эксперта';
          setError(errorMsg);
        }
      }
    });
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
        const response = await axios.put(`${API_BASE_URL}/api/v1/experts/${editingExpert.id}`, expertData);
        const updated = response.data;
        setExperts(prev => {
          const result = prev.map(e => e.id === editingExpert.id ? { ...e, ...updated } : e);
          _expertsCache = result;
          return result;
        });
      } else {
        // Create new expert
        const response = await axios.post(`${API_BASE_URL}/api/v1/experts`, expertData);
        const created = response.data;
        setExperts(prev => {
          const result = [created, ...prev];
          _expertsCache = result;
          return result;
        });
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
    // Don't navigate if clicking on action buttons or checkboxes
    if (e.target.closest('.expert-action-button') || e.target.closest('.expert-table-actions-cell') || e.target.closest('.expert-select-cell')) {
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

  // Multi-select handlers
  const toggleExpertSelection = (expertId) => {
    setSelectedExperts(prev => {
      const next = new Set(prev);
      if (next.has(expertId)) {
        next.delete(expertId);
      } else {
        next.add(expertId);
      }
      if (next.size > 0) {
        setSelectMode(true);
      } else {
        setSelectMode(false);
      }
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (selectedExperts.size === displayedExperts.length) {
      setSelectedExperts(new Set());
      setSelectMode(false);
    } else {
      setSelectedExperts(new Set(displayedExperts.map(e => e.id)));
      setSelectMode(true);
    }
  };

  const handleDeleteSelected = () => {
    if (selectedExperts.size === 0) return;
    const count = selectedExperts.size;
    const word = count === 1 ? 'эксперта' : count < 5 ? 'экспертов' : 'экспертов';
    setConfirmDialog({
      title: 'Удалить выбранных',
      message: `Удалить ${count} ${word}? Это действие нельзя отменить.`,
      confirmText: `Удалить (${count})`,
      cancelText: 'Отмена',
      onConfirm: async () => {
        setConfirmDialog(null);
        try {
          const idsToDelete = [...selectedExperts];
          await Promise.all(
            idsToDelete.map(id =>
              axios.delete(`${API_BASE_URL}/api/v1/experts/${id}`)
            )
          );
          const deletedSet = new Set(idsToDelete);
          setExperts(prev => {
            const result = prev.filter(e => !deletedSet.has(e.id));
            _expertsCache = result;
            return result;
          });
          setSelectedExperts(new Set());
          setSelectMode(false);
        } catch (err) {
          console.error('Error deleting experts:', err);
          setError('Ошибка удаления экспертов');
        }
      }
    });
  };

  return (
    <div className="expert-selection-container">
      <div className="expert-selection-header">
        <h2>Подбор Эксперта</h2>
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', marginLeft: 'auto' }}>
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
            Офферы
          </button>
          <button
            className="expert-offers-library-button"
            onClick={() => navigate('/objections')}
            title="Отработка возражений"
          >
            Возражения
          </button>
          <button
            className="expert-add-folder-button"
            onClick={() => setShowAddFolderModal(true)}
            title="Создать папку для экспертов"
          >
            Новая папка
          </button>
          <button
            className="expert-add-button"
            onClick={handleAddExpert}
          >
            Добавить эксперта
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
          <div className="expert-folders-container">
            {/* Folders */}
            {folders.map((folder) => {
              const folderExperts = displayedExperts.filter(e => e.folder_id === folder.id);
              const isExpanded = expandedFolders[folder.id];

              return (
                <div
                  key={folder.id}
                  className={`expert-folder ${dragOverFolder === folder.id ? 'expert-folder-drag-over' : ''}`}
                  onDragOver={(e) => handleDragOver(e, folder.id)}
                  onDragLeave={(e) => handleDragLeave(e, folder.id)}
                  onDrop={(e) => handleDropOnFolder(e, folder.id)}
                >
                  <div className="expert-folder-header">
                    <div className="expert-folder-header-left" onClick={() => toggleFolder(folder.id)}>
                      <span className="expert-folder-icon">
                        {isExpanded ? '📂' : '📁'}
                      </span>
                      <span className="expert-folder-name">{folder.name}</span>
                      <span className="expert-folder-count">({folderExperts.length})</span>
                    </div>
                    <button
                      className="expert-folder-delete-button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteFolder(folder.id);
                      }}
                      title="Удалить папку"
                    >
                      🗑️
                    </button>
                  </div>

                  {isExpanded && folderExperts.length > 0 && (
                    <div className="expert-folder-content">
                      <table className="expert-table expert-table-in-folder">
                        <thead>
                          <tr>
                            <th className="expert-table-header expert-table-select-header"></th>
                            <th className="expert-table-header">Имя</th>
                            <th className="expert-table-header">Ниша</th>
                            <th className="expert-table-header">Приоритет</th>
                            <th className="expert-table-header">Описание</th>
                            <th className="expert-table-header expert-table-actions">Действия</th>
                          </tr>
                        </thead>
                        <tbody>
                          {folderExperts.map((expert) => (
                            <tr
                              key={expert.id}
                              className={`expert-table-row expert-table-row-clickable ${selectedExperts.has(expert.id) ? 'expert-table-row-selected' : ''}`}
                              draggable
                              onDragStart={() => handleDragStart(expert)}
                              onDragEnd={handleDragEnd}
                              onClick={(e) => handleRowClick(expert.id, e)}
                            >
                              <td className="expert-table-cell expert-select-cell" onClick={(e) => e.stopPropagation()}>
                                <label className="expert-checkbox-wrapper">
                                  <input
                                    type="checkbox"
                                    checked={selectedExperts.has(expert.id)}
                                    onChange={() => toggleExpertSelection(expert.id)}
                                  />
                                  <span className="expert-checkbox-custom"></span>
                                </label>
                              </td>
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
                                  className="expert-action-button expert-move-out-button"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleMoveExpertOut(expert);
                                  }}
                                  title="Вынести из папки"
                                >
                                  ⬇️
                                </button>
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
              );
            })}

            {/* Experts without folder - always visible to allow dragging experts out */}
            {(() => {
              const expertsWithoutFolder = displayedExperts.filter(e => !e.folder_id);
              
              return (
                <div 
                  className={`expert-table-wrapper expert-table-wrapper-outside ${dragOverOutside ? 'expert-table-wrapper-drag-over' : ''}`}
                  onDragOver={(e) => handleDragOver(e, null, true)}
                  onDragLeave={(e) => handleDragLeave(e, null, true)}
                  onDrop={handleDropOutsideFolder}
                >
                  {dragOverOutside && draggedExpert?.folder_id && (
                    <div className="expert-drop-hint-inline">⬇️ Отпустите здесь, чтобы вынести из папки</div>
                  )}
                  {expertsWithoutFolder.length === 0 ? (
                    <div className="expert-empty-drop-zone">
                      {dragOverOutside && draggedExpert?.folder_id ? (
                        <p>Отпустите эксперта здесь</p>
                      ) : (
                        <p className="expert-empty-zone-text">Перетащите эксперта из папки сюда</p>
                      )}
                    </div>
                  ) : (
                    <table className="expert-table">
                    <thead>
                      <tr>
                        <th className="expert-table-header expert-table-select-header">
                          <label className="expert-checkbox-wrapper">
                            <input
                              type="checkbox"
                              checked={displayedExperts.length > 0 && selectedExperts.size === displayedExperts.length}
                              onChange={toggleSelectAll}
                            />
                            <span className="expert-checkbox-custom"></span>
                          </label>
                        </th>
                        <th className="expert-table-header">Имя</th>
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
                      {expertsWithoutFolder.map((expert) => (
                        <tr
                          key={expert.id}
                          className={`expert-table-row expert-table-row-clickable ${selectedExperts.has(expert.id) ? 'expert-table-row-selected' : ''}`}
                          draggable
                          onDragStart={() => handleDragStart(expert)}
                          onDragEnd={handleDragEnd}
                          onClick={(e) => handleRowClick(expert.id, e)}
                        >
                          <td className="expert-table-cell expert-select-cell" onClick={(e) => e.stopPropagation()}>
                            <label className="expert-checkbox-wrapper">
                              <input
                                type="checkbox"
                                checked={selectedExperts.has(expert.id)}
                                onChange={() => toggleExpertSelection(expert.id)}
                              />
                              <span className="expert-checkbox-custom"></span>
                            </label>
                          </td>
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
                  )}
                </div>
              );
            })()}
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

      {/* Floating Selection Bar */}
      {selectedExperts.size > 0 && (
        <div className="expert-select-bar">
          <span className="expert-select-bar-count">
            Выбрано: {selectedExperts.size}
          </span>
          <button
            className="expert-select-bar-delete"
            onClick={handleDeleteSelected}
          >
            Удалить выбранных
          </button>
        </div>
      )}

      {/* Confirm Delete Dialog */}
      {confirmDialog && (
        <div className="expert-modal-overlay" onClick={() => setConfirmDialog(null)}>
          <div className="expert-confirm-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="expert-confirm-icon">🗑️</div>
            <h3 className="expert-confirm-title">{confirmDialog.title}</h3>
            <p className="expert-confirm-message">{confirmDialog.message}</p>
            <div className="expert-confirm-actions">
              <button
                className="expert-confirm-cancel-btn"
                onClick={() => setConfirmDialog(null)}
              >
                {confirmDialog.cancelText}
              </button>
              <button
                className="expert-confirm-delete-btn"
                onClick={confirmDialog.onConfirm}
              >
                {confirmDialog.confirmText}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Folder Creation Modal */}
      {showAddFolderModal && (
        <div className="expert-modal-overlay" onClick={() => setShowAddFolderModal(false)}>
          <div className="expert-modal-content" onClick={(e) => e.stopPropagation()}>
            <h3>Создать папку</h3>
            <div className="expert-form-group">
              <label htmlFor="folder-name">Название папки</label>
              <input
                id="folder-name"
                type="text"
                value={newFolderName}
                onChange={(e) => setNewFolderName(e.target.value)}
                placeholder="Введите название папки"
                autoFocus
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    handleAddFolder();
                  }
                }}
              />
            </div>
            <div className="expert-modal-actions">
              <button type="button" className="expert-cancel-button" onClick={() => setShowAddFolderModal(false)}>
                Отмена
              </button>
              <button type="button" className="expert-save-button" onClick={handleAddFolder}>
                Создать
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ExpertSelection;
