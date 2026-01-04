import React, { useState, useEffect, useCallback } from 'react';
import { getMaterials, uploadMaterial, deleteMaterial, downloadMaterial } from '../api/materials';
import './Materials.css';

function Materials() {
  const [materials, setMaterials] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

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

  useEffect(() => {
    loadMaterials();
  }, [loadMaterials]);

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
        <div className="upload-section">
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

      {materials.length === 0 ? (
        <div className="materials-empty">
          <p>У вас пока нет материалов</p>
          <p className="materials-empty-hint">Нажмите "Добавить материал" для загрузки файлов</p>
        </div>
      ) : (
        <div className="materials-list">
          {materials.map((material) => (
            <div key={material.id} className={`material-item ${material.is_system ? 'material-item-system' : 'material-item-user'}`}>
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
}

export default Materials;

