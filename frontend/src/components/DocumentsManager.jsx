import React, { useState, useEffect, useRef } from 'react';
import { documentsAPI } from '../api/lightrag';
import './DocumentsManager.css';

// Компонент для отображения процесса обработки документа
function ProcessingIndicator({ document }) {
  const stages = [
    { key: 'pending', label: '⏳ Ожидание обработки' },
    { key: 'processing', label: '⚙️ Обработка документа' },
    { key: 'chunking', label: '✂️ Разбиение на чанки' },
    { key: 'embedding', label: '🧮 Векторизация' },
    { key: 'indexing', label: '📊 Индексация в граф' }
  ];

  // Упрощенная логика - показываем все этапы, активный определяется по статусу
  const currentStatus = document.status?.toLowerCase() || 'pending';
  const activeStageIndex = stages.findIndex(s => s.key === currentStatus);
  
  const getStageStatus = (stageIndex) => {
    if (activeStageIndex === -1) {
      // Если статус не найден, показываем первый этап как активный
      return stageIndex === 0 ? 'active' : 'pending';
    }
    if (stageIndex < activeStageIndex) return 'completed';
    if (stageIndex === activeStageIndex) return 'active';
    return 'pending';
  };

  const getProgress = () => {
    if (activeStageIndex === -1) return 20; // Если статус неизвестен, показываем минимальный прогресс
    return Math.round(((activeStageIndex + 1) / stages.length) * 100);
  };

  // Логирование для отладки
  if (import.meta.env.DEV) {
    console.log('ProcessingIndicator - document:', document);
    console.log('ProcessingIndicator - currentStatus:', currentStatus);
    console.log('ProcessingIndicator - activeStageIndex:', activeStageIndex);
  }

  return (
    <div className="processing-indicator">
      <div className="processing-header">
        <span className="processing-title">Обработка документа: {document.filename || document.id || 'Без названия'}</span>
        <span className="processing-progress">{getProgress()}%</span>
      </div>
      <div className="processing-stages">
        {stages.map((stage, index) => {
          const status = getStageStatus(index);
          return (
            <div key={stage.key} className={`processing-stage ${status}`}>
              <div className="stage-label">{stage.label}</div>
              {status === 'active' && <div className="stage-spinner">⟳</div>}
            </div>
          );
        })}
      </div>
      <div className="processing-progress-bar">
        <div 
          className="processing-progress-fill" 
          style={{ width: `${getProgress()}%` }}
        />
      </div>
      <div className="processing-status-info">
        <small style={{ color: '#a0a0a0', fontSize: '12px' }}>
          Статус: {document.status || 'неизвестно'}
        </small>
      </div>
    </div>
  );
}

function DocumentsManager() {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState(null);
  const pollingIntervalRef = useRef(null);

  useEffect(() => {
    loadDocuments();
  }, [page]);

  // Polling для документов в процессе обработки
  useEffect(() => {
    const hasProcessingDocs = documents.some(
      doc => {
        const status = doc.status?.toLowerCase();
        return status === 'processing' || status === 'pending';
      }
    );

    if (hasProcessingDocs && !pollingIntervalRef.current) {
      // Обновляем статус каждые 3 секунды
      pollingIntervalRef.current = setInterval(() => {
        loadDocuments();
      }, 3000);
      console.log('Started polling for processing documents');
    } else if (!hasProcessingDocs && pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
      pollingIntervalRef.current = null;
      console.log('Stopped polling - no processing documents');
    }

    return () => {
      if (pollingIntervalRef.current) {
        clearInterval(pollingIntervalRef.current);
        pollingIntervalRef.current = null;
      }
    };
  }, [documents]);

  const loadDocuments = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await documentsAPI.getDocuments(page, 10);
      setDocuments(data.documents || data.items || []);
      setTotalPages(data.pagination?.total_pages || data.pagination?.total_count ? Math.ceil(data.pagination.total_count / 10) : 1);
    } catch (error) {
      // Не логируем ошибку в консоль, если это просто недоступность сервиса
      if (error.code === 'ERR_NETWORK' || error.message?.includes('CONNECTION_REFUSED')) {
        setError('LightRAG недоступен. Убедитесь, что сервис запущен на порту 9621.');
        setDocuments([]); // Показываем пустой список вместо ошибки
      } else {
        console.error('Error loading documents:', error);
        const errorMsg = error.response?.data?.detail || error.message;
        const errorText = Array.isArray(errorMsg) ? errorMsg.map(e => e.msg || e).join(', ') : String(errorMsg);
        setError('Ошибка загрузки документов: ' + errorText);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) {
      event.target.value = ''; // Сбросить input
      return;
    }

    // Немедленно обновляем UI для визуальной обратной связи
    setUploading(true);
    setUploadProgress(0);
    setError(null);
    
    // Даем браузеру время обновить UI перед началом запроса
    await new Promise(resolve => setTimeout(resolve, 50));
    
    try {
      console.log('Starting file upload:', file.name, 'Size:', file.size);
      
      // Загружаем файл с отслеживанием прогресса (как в LightRAG)
      const response = await documentsAPI.uploadDocument(file, (percentCompleted) => {
        console.log(`Upload progress: ${percentCompleted}%`);
        setUploadProgress(percentCompleted);
      });
      
      console.log('File upload successful:', response);
      
      // Проверяем статус ответа (как в LightRAG)
      if (response.status === 'duplicated') {
        setError('Файл уже существует: ' + file.name);
        setUploadProgress(100);
      } else if (response.status !== 'success') {
        setError(response.message || 'Ошибка загрузки документа');
        setUploadProgress(100);
      } else {
        // Успешная загрузка
        setUploadProgress(100);
        
        // Небольшая задержка для визуального эффекта
        await new Promise(resolve => setTimeout(resolve, 300));
        
        // Перезагрузить список документов
        await loadDocuments();
      }
      
      // Сбросить input
      event.target.value = '';
      
    } catch (error) {
      console.error('Error uploading document:', error);
      console.error('Error details:', {
        code: error.code,
        message: error.message,
        response: error.response?.data,
        status: error.response?.status,
        url: error.config?.url
      });
      
      // Более детальная обработка ошибок (как в LightRAG)
      let errorMessage = 'Ошибка загрузки документа';
      
      if (error.code === 'ERR_NETWORK' || error.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу LightRAG.';
      } else if (error.code === 'ECONNREFUSED' || error.message?.includes('CONNECTION_REFUSED')) {
        errorMessage = 'Сервер LightRAG недоступен. Убедитесь, что сервис запущен на порту 9621.';
      } else if (error.response) {
        // Сервер ответил с ошибкой
        const detail = error.response.data?.detail || error.response.data?.message;
        if (Array.isArray(detail)) {
          errorMessage = 'Ошибка сервера: ' + detail.map(e => e.msg || e).join(', ');
        } else if (detail) {
          errorMessage = 'Ошибка сервера: ' + detail;
        } else {
          errorMessage = `Ошибка сервера: ${error.response.status} ${error.response.statusText}`;
        }
      } else if (error.message) {
        errorMessage = 'Ошибка: ' + error.message;
      }
      
      setError(errorMessage);
      setUploadProgress(100); // Показываем 100% при ошибке (как в LightRAG)
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (docId) => {
    if (!confirm('Удалить документ?')) return;
    
    setError(null);
    try {
      const result = await documentsAPI.deleteDocument(docId);
      
      // Проверяем статус ответа (как в LightRAG)
      if (result.status === 'deletion_started') {
        // Успешно начато удаление - просто перезагружаем страницу
        console.log('Deletion started:', result.message);
        
        // Небольшая задержка, чтобы сервер успел обработать запрос
        setTimeout(() => {
          window.location.reload();
        }, 500);
      } else if (result.status === 'busy') {
        setError('Система занята обработкой других документов. Попробуйте позже.');
      } else if (result.status === 'not_allowed') {
        setError('Удаление не разрешено: ' + (result.message || ''));
      } else {
        setError('Неизвестный статус удаления: ' + (result.message || ''));
      }
    } catch (error) {
      console.error('Error deleting document:', error);
      console.error('Error details:', {
        code: error.code,
        message: error.message,
        response: error.response?.data,
        status: error.response?.status
      });
      
      // Более детальная обработка ошибок
      let errorMessage = 'Ошибка удаления документа';
      
      if (error.code === 'ERR_NETWORK' || error.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу LightRAG.';
      } else if (error.code === 'ECONNREFUSED' || error.message?.includes('CONNECTION_REFUSED')) {
        errorMessage = 'Сервер LightRAG недоступен. Убедитесь, что сервис запущен на порту 9621.';
      } else if (error.response) {
        const detail = error.response.data?.detail || error.response.data?.message;
        if (Array.isArray(detail)) {
          errorMessage = 'Ошибка сервера: ' + detail.map(e => e.msg || e).join(', ');
        } else if (detail) {
          errorMessage = 'Ошибка сервера: ' + detail;
        } else {
          errorMessage = `Ошибка сервера: ${error.response.status} ${error.response.statusText}`;
        }
      } else if (error.message) {
        errorMessage = 'Ошибка: ' + error.message;
      }
      
      setError(errorMessage);
    }
  };

  const getStatusBadge = (status) => {
    const statusMap = {
      'pending': { text: 'Ожидает', class: 'status-pending' },
      'processing': { text: 'Обрабатывается', class: 'status-processing' },
      'completed': { text: 'Завершен', class: 'status-completed' },
      'failed': { text: 'Ошибка', class: 'status-failed' }
    };
    const statusInfo = statusMap[status] || { text: status, class: 'status-unknown' };
    return <span className={`status-badge ${statusInfo.class}`}>{statusInfo.text}</span>;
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

  return (
    <div className="documents-manager">
      <div className="documents-header">
        <h2>📄 Управление документами (LightRAG)</h2>
        <div className="upload-section">
          <input
            type="file"
            id="document-upload"
            onChange={handleFileUpload}
            disabled={uploading}
            accept=".pdf,.txt,.md,.docx"
            style={{ display: 'none' }}
          />
          <label htmlFor="document-upload" className={`upload-button ${uploading ? 'uploading' : ''}`}>
            {uploading ? 'Загрузка в LightRAG...' : '📤 Загрузить в LightRAG'}
          </label>
        </div>
      </div>

      {error && (
        <div className="error-message">
          ⚠️ {error}
        </div>
      )}

      {uploading && (
        <div className="upload-status">
          <div className="upload-indicator">
            <div className="upload-spinner">⟳</div>
            <span>Загрузка файла в LightRAG... {uploadProgress}%</span>
          </div>
          <div className="upload-progress-bar">
            <div 
              className="upload-progress-fill" 
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
        </div>
      )}

      {loading ? (
        <div className="loading">Загрузка списка документов...</div>
      ) : (
        <>
          <table className="documents-table">
            <thead>
              <tr>
                <th>Название</th>
                <th>Статус</th>
                <th>Дата создания</th>
                <th>Действия</th>
              </tr>
            </thead>
            <tbody>
              {documents.length === 0 ? (
                <tr>
                  <td colSpan="4" className="empty-state">
                    Нет документов. Загрузите первый документ.
                  </td>
                </tr>
              ) : (
                documents.map((doc) => (
                  <React.Fragment key={doc.id || doc.filename}>
                    <tr>
                      <td>{doc.filename || doc.id || 'Без названия'}</td>
                      <td>{getStatusBadge(doc.status)}</td>
                      <td>{formatDate(doc.created_at)}</td>
                      <td>
                        <button
                          onClick={() => handleDelete(doc.id)}
                          className="delete-button"
                          title="Удалить документ"
                        >
                          🗑️
                        </button>
                      </td>
                    </tr>
                    {(() => {
                      const status = doc.status?.toLowerCase();
                      const showIndicator = status === 'processing' || status === 'pending';
                      return showIndicator ? (
                        <tr>
                          <td colSpan="4" style={{ padding: '15px', background: '#1a1a1a' }}>
                            <ProcessingIndicator document={doc} />
                          </td>
                        </tr>
                      ) : null;
                    })()}
                  </React.Fragment>
                ))
              )}
            </tbody>
          </table>

          {totalPages > 1 && (
            <div className="pagination">
              <button
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1}
                className="pagination-button"
              >
                ← Назад
              </button>
              <span className="pagination-info">Страница {page} из {totalPages}</span>
              <button
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="pagination-button"
              >
                Вперед →
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default DocumentsManager;

