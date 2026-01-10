import React, { useState, useEffect, useCallback } from 'react';
import { getMaterials, uploadMaterial, deleteMaterial, downloadMaterial, moveMaterialToFolder } from '../api/materials';
import { foldersAPI } from '../api/folders';
import './Materials.css';

function Materials() {
  const [materials, setMaterials] = useState([]);
  const [folders, setFolders] = useState([]);
  const [expandedFolders, setExpandedFolders] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [showAddFolderModal, setShowAddFolderModal] = useState(false);
  const [newFolderName, setNewFolderName] = useState('');
  const [draggedMaterial, setDraggedMaterial] = useState(null);
  const [dragOverFolder, setDragOverFolder] = useState(null);
  const [dragOverOutside, setDragOverOutside] = useState(false);

  const loadMaterials = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await getMaterials();
      setMaterials(data);
    } catch (e) {
      console.error('Error loading materials:', e);
      setError('Ошибка загрузки материалов');
      setMaterials([]);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadFolders = useCallback(async () => {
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
  }, []);

  useEffect(() => {
    loadMaterials();
    loadFolders();
  }, [loadMaterials, loadFolders]);

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) {
      event.target.value = '';
      return;
    }

    setUploading(true);
    setUploadProgress(0);
    setError(null);

    try {
      await uploadMaterial(file, null, (progress) => {
        setUploadProgress(progress);
      });

      setUploadProgress(100);
      await new Promise(resolve => setTimeout(resolve, 300));
      await loadMaterials();
    } catch (e) {
      console.error('Error uploading material:', e);
      setError(e.response?.data?.detail || 'Ошибка загрузки файла');
    } finally {
      setUploading(false);
      setUploadProgress(0);
      event.target.value = '';
    }
  };

  const handleDownload = async (material) => {
    try {
      const blob = await downloadMaterial(material.id);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = material.filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (e) {
      console.error('Error downloading material:', e);
      setError('Ошибка скачивания файла');
    }
  };

  const handleDelete = async (materialId) => {
    if (!window.confirm('Вы уверены, что хотите удалить этот материал?')) {
      return;
    }

    try {
      await deleteMaterial(materialId);
      await loadMaterials();
    } catch (e) {
      console.error('Error deleting material:', e);
      setError(e.response?.data?.detail || 'Ошибка удаления материала');
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  const formatDate = (dateString) => {
    if (!dateString) return '-';
    try {
      return new Date(dateString).toLocaleDateString('ru-RU', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return dateString;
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

  const handleDeleteFolder = async (folderId) => {
    if (!window.confirm('Удалить папку? Материалы останутся без папки.')) {
      return;
    }

    try {
      await foldersAPI.deleteFolder(folderId);
      await Promise.all([loadFolders(), loadMaterials()]);
    } catch (err) {
      console.error('Error deleting folder:', err);
      setError('Ошибка удаления папки');
    }
  };

  const toggleFolder = (folderId) => {
    setExpandedFolders(prev => ({
      ...prev,
      [folderId]: !prev[folderId]
    }));
  };

  // Drag and drop handlers
  const handleDragStart = (material) => {
    setDraggedMaterial(material);
  };

  const handleDragEnd = () => {
    setDraggedMaterial(null);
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
    if (!draggedMaterial || draggedMaterial.is_system) return;

    try {
      await moveMaterialToFolder(draggedMaterial.id, folderId);
      await loadMaterials();
      setDraggedMaterial(null);
    } catch (err) {
      console.error('Error moving material to folder:', err);
      setError('Ошибка перемещения материала');
    }
  };

  const handleDropOutsideFolder = async (e) => {
    e.preventDefault();
    setDragOverFolder(null);
    setDragOverOutside(false);
    if (!draggedMaterial || draggedMaterial.is_system) return;

    if (draggedMaterial.folder_id !== null) {
      try {
        await moveMaterialToFolder(draggedMaterial.id, null);
        await loadMaterials();
        setDraggedMaterial(null);
      } catch (err) {
        console.error('Error removing material from folder:', err);
        setError('Ошибка удаления материала из папки');
      }
    }
  };

  const handleMoveMaterialOut = async (material) => {
    if (!material.folder_id || material.is_system) return;
    
    try {
      await moveMaterialToFolder(material.id, null);
      await loadMaterials();
    } catch (err) {
      console.error('Error moving material out of folder:', err);
      setError('Ошибка перемещения материала из папки');
    }
  };

  if (loading && materials.length === 0) {
    return (
      <div className="materials-page">
        <div className="materials-loading">Загрузка материалов...</div>
      </div>
    );
  }

  return (
    <div className="materials-page">
      <div className="materials-header">
        <h1>📎 Материалы</h1>
        <div className="upload-section" style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
          <button
            className="material-add-folder-button"
            onClick={() => setShowAddFolderModal(true)}
            title="Создать папку для материалов"
          >
            📁 Создать папку
          </button>
          <input
            type="file"
            id="material-upload"
            onChange={handleFileUpload}
            disabled={uploading}
            style={{ display: 'none' }}
          />
          <label htmlFor="material-upload" className={`upload-button ${uploading ? 'uploading' : ''}`}>
            {uploading ? `Загрузка... ${uploadProgress}%` : '📤 Добавить материал'}
          </label>
        </div>
      </div>

      {error && (
        <div className="materials-alert materials-alert-error">
          {error}
        </div>
      )}

      {uploading && (
        <div className="upload-progress-bar">
          <div className="upload-progress-fill" style={{ width: `${uploadProgress}%` }}></div>
        </div>
      )}

      {materials.length === 0 && folders.length === 0 ? (
        <div className="materials-empty">
          <p>У вас пока нет материалов</p>
          <p className="materials-empty-hint">Нажмите "Добавить материал" для загрузки файлов</p>
        </div>
      ) : (
        <div className="materials-folders-container">
          {/* Folders */}
          {folders.map((folder) => {
            const folderMaterials = materials.filter(m => m.folder_id === folder.id && !m.is_system);
            const isExpanded = expandedFolders[folder.id];

            return (
              <div
                key={folder.id}
                className={`material-folder ${dragOverFolder === folder.id ? 'material-folder-drag-over' : ''}`}
                onDragOver={(e) => handleDragOver(e, folder.id)}
                onDragLeave={(e) => handleDragLeave(e, folder.id)}
                onDrop={(e) => handleDropOnFolder(e, folder.id)}
              >
                <div className="material-folder-header">
                  <div className="material-folder-header-left" onClick={() => toggleFolder(folder.id)}>
                    <span className="material-folder-icon">
                      {isExpanded ? '📂' : '📁'}
                    </span>
                    <span className="material-folder-name">{folder.name}</span>
                    <span className="material-folder-count">({folderMaterials.length})</span>
                  </div>
                  <button
                    className="material-folder-delete-button"
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDeleteFolder(folder.id);
                    }}
                    title="Удалить папку"
                  >
                    🗑️
                  </button>
                </div>

                {isExpanded && folderMaterials.length > 0 && (
                  <div className="material-folder-content">
                    <div className="materials-list">
                      {folderMaterials.map((material) => (
                        <div
                          key={material.id}
                          className={`material-item ${material.is_system ? 'material-item-system' : 'material-item-user'}`}
                          draggable={!material.is_system}
                          onDragStart={() => handleDragStart(material)}
                          onDragEnd={handleDragEnd}
                        >
                          <div className="material-info">
                            <div className="material-name">
                              {material.name}
                              {material.is_system ? (
                                <span className="material-system-badge" title="Системный материал (доступен всем пользователям)">
                                  🌐 Системный
                                </span>
                              ) : (
                                <span className="material-user-badge" title="Ваш личный материал">
                                  👤 Личный
                                </span>
                              )}
                            </div>
                            <div className="material-details">
                              <span className="material-source">
                                {material.is_system ? '📋 Программный файл' : '📎 Ваш файл'}
                              </span>
                              <span className="material-filename">{material.filename}</span>
                              <span className="material-size">{formatFileSize(material.file_size)}</span>
                              <span className="material-date">{formatDate(material.created_at)}</span>
                            </div>
                          </div>
                          <div className="material-actions">
                            {!material.is_system && (
                              <button
                                className="material-button material-button-move-out"
                                onClick={() => handleMoveMaterialOut(material)}
                                title="Вынести из папки"
                              >
                                ⬇️
                              </button>
                            )}
                            <button
                              className="material-button material-button-download"
                              onClick={() => handleDownload(material)}
                              title="Скачать"
                            >
                              ⬇️ Скачать
                            </button>
                            <button
                              className="material-button material-button-delete"
                              onClick={() => handleDelete(material.id)}
                              title={material.is_system ? "Системные материалы может удалить только администратор" : "Удалить"}
                              disabled={material.is_system}
                            >
                              🗑️ Удалить
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {/* Materials without folder - always visible to allow dragging materials out */}
          {(() => {
            const materialsWithoutFolder = materials.filter(m => !m.folder_id || m.is_system);
            
            return (
              <div 
                className={`materials-list-wrapper materials-list-wrapper-outside ${dragOverOutside ? 'materials-list-wrapper-drag-over' : ''}`}
                onDragOver={(e) => handleDragOver(e, null, true)}
                onDragLeave={(e) => handleDragLeave(e, null, true)}
                onDrop={handleDropOutsideFolder}
              >
                {dragOverOutside && draggedMaterial?.folder_id && (
                  <div className="material-drop-hint-inline">⬇️ Отпустите здесь, чтобы вынести из папки</div>
                )}
                {materialsWithoutFolder.length === 0 ? (
                  <div className="materials-empty-drop-zone">
                    {dragOverOutside && draggedMaterial?.folder_id ? (
                      <p>Отпустите материал здесь</p>
                    ) : (
                      <p className="materials-empty-zone-text">Перетащите материал из папки сюда</p>
                    )}
                  </div>
                ) : (
                  <div className="materials-list">
                    {materialsWithoutFolder.map((material) => (
                      <div
                        key={material.id}
                        className={`material-item ${material.is_system ? 'material-item-system' : 'material-item-user'}`}
                        draggable={!material.is_system}
                        onDragStart={() => handleDragStart(material)}
                        onDragEnd={handleDragEnd}
                      >
                        <div className="material-info">
                          <div className="material-name">
                            {material.name}
                            {material.is_system ? (
                              <span className="material-system-badge" title="Системный материал (доступен всем пользователям)">
                                🌐 Системный
                              </span>
                            ) : (
                              <span className="material-user-badge" title="Ваш личный материал">
                                👤 Личный
                              </span>
                            )}
                          </div>
                          <div className="material-details">
                            <span className="material-source">
                              {material.is_system ? '📋 Программный файл' : '📎 Ваш файл'}
                            </span>
                            <span className="material-filename">{material.filename}</span>
                            <span className="material-size">{formatFileSize(material.file_size)}</span>
                            <span className="material-date">{formatDate(material.created_at)}</span>
                          </div>
                        </div>
                        <div className="material-actions">
                          <button
                            className="material-button material-button-download"
                            onClick={() => handleDownload(material)}
                            title="Скачать"
                          >
                            ⬇️ Скачать
                          </button>
                          <button
                            className="material-button material-button-delete"
                            onClick={() => handleDelete(material.id)}
                            title={material.is_system ? "Системные материалы может удалить только администратор" : "Удалить"}
                            disabled={material.is_system}
                          >
                            🗑️ Удалить
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })()}
        </div>
      )}

      {/* Folder Creation Modal */}
      {showAddFolderModal && (
        <div className="material-modal-overlay" onClick={() => setShowAddFolderModal(false)}>
          <div className="material-modal-content" onClick={(e) => e.stopPropagation()}>
            <h3>Создать папку</h3>
            <div className="material-form-group">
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
            <div className="material-modal-actions">
              <button type="button" className="material-cancel-button" onClick={() => setShowAddFolderModal(false)}>
                Отмена
              </button>
              <button type="button" className="material-save-button" onClick={handleAddFolder}>
                Создать
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Materials;

