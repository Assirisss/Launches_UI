import React, { useState, useEffect, useRef, useCallback } from 'react';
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
        <span className="processing-title">Обработка документа: {document.filename || document.file_path || document.id || 'Без названия'}</span>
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

// Нормализация статусов от LightRAG API (UPPERCASE → lowercase)
const normalizeStatus = (status) => {
  if (!status) return 'pending';
  const s = status.toLowerCase();
  if (s === 'processed') return 'completed';
  if (s === 'preprocessed') return 'processing';
  return s; // pending, processing, failed — уже совпадают
};

function DocumentsManager() {
  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState(null);
  const pollingIntervalRef = useRef(null);

  const loadDocuments = useCallback(async (silentUpdate = false) => {
    if (!silentUpdate) {
      setLoading(true);
    }
    setError(null);
    try {
      const data = await documentsAPI.getDocuments(page, 10);
      console.log('Loaded documents:', data);
      const docs = (data.documents || data.items || []).map(doc => ({
        ...doc,
        status: normalizeStatus(doc.status),
        filename: doc.file_path || doc.filename || null
      }));
      setDocuments(docs);
      setTotalPages(data.pagination?.total_pages || data.pagination?.total_count ? Math.ceil(data.pagination.total_count / 10) : 1);
    } catch (error) {
      // Не логируем ошибку в консоль, если это просто недоступность сервиса
      if (error.code === 'ERR_NETWORK' || error.message?.includes('CONNECTION_REFUSED')) {
        if (!silentUpdate) {
          setError('LightRAG недоступен. Убедитесь, что сервис запущен на порту 9621.');
          setDocuments([]); // Показываем пустой список вместо ошибки
        }
      } else {
        console.error('Error loading documents:', error);
        const errorMsg = error.response?.data?.detail || error.message;
        const errorText = Array.isArray(errorMsg) ? errorMsg.map(e => e.msg || e).join(', ') : String(errorMsg);
        if (!silentUpdate) {
          setError('Ошибка загрузки документов: ' + errorText);
        }
      }
    } finally {
      if (!silentUpdate) {
        setLoading(false);
      }
    }
  }, [page]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  // Polling для документов в процессе обработки
  useEffect(() => {
    const hasProcessingDocs = documents.some(
      doc => {
        const status = doc.status?.toLowerCase();
        return status === 'processing' || status === 'pending';
      }
    );

    if (hasProcessingDocs && !pollingIntervalRef.current) {
      // Обновляем статус каждые 3 секунды БЕЗ индикатора загрузки
      pollingIntervalRef.current = setInterval(() => {
        loadDocuments(true); // silentUpdate = true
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documents]);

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
        
        // Сразу добавляем документ в список со статусом "pending"
        const newDocument = {
          id: response.document_id || file.name,
          filename: file.name,
          status: 'pending',
          created_at: new Date().toISOString()
        };
        
        setDocuments(prevDocs => [newDocument, ...prevDocs]);
        // Polling (useEffect) подхватит документ со статусом pending и обновит через 3 сек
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

  const handleDelete = useCallback(async (docId) => {
    console.log('handleDelete called with docId:', docId);
    
    if (!docId) {
      console.error('docId is undefined or empty');
      setError('Ошибка: ID документа не найден');
      return;
    }
    
    // Просим подтверждение через confirm (временно убираем для тестирования)
    // const confirmed = confirm('Вы уверены, что хотите удалить этот документ?');
    // console.log('Confirm dialog result:', confirmed);
    // if (!confirmed) {
    //   console.log('User cancelled deletion');
    //   return;
    // }
    
    console.log('Starting deletion for docId:', docId);
    setError(null);
    
    // Оптимистичное обновление UI - сразу удаляем из списка
    setDocuments(prevDocs => prevDocs.filter(doc => doc.id !== docId));
    
    try {
      // Передаем delete_file=true чтобы удалить физический файл
      const result = await documentsAPI.deleteDocument(docId, true, false);
      console.log('Delete API response:', result);
      
      // Проверяем статус ответа (как в LightRAG)
      if (result.status === 'deletion_started') {
        // Успешно начато удаление - документ уже удален из UI
        console.log('Deletion started:', result.message);
        setError(null);
      } else if (result.status === 'busy') {
        // Если сервер занят, возвращаем документ обратно в список
        setError('Система занята обработкой других документов. Попробуйте позже.');
        // Перезагружаем список, чтобы вернуть документ
        loadDocuments(false);
      } else if (result.status === 'not_allowed') {
        setError('Удаление не разрешено: ' + (result.message || ''));
        // Перезагружаем список, чтобы вернуть документ
        loadDocuments(false);
      } else {
        setError('Неизвестный статус удаления: ' + (result.message || ''));
        // Перезагружаем список, чтобы вернуть документ
        loadDocuments(false);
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
      // При ошибке возвращаем документ обратно в список
      loadDocuments(false);
    }
  }, [loadDocuments]);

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

  console.log('DocumentsManager render:', { documentsCount: documents.length, loading, error });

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
            <colgroup>
              <col style={{ width: '45%' }} />
              <col style={{ width: '20%' }} />
              <col style={{ width: '25%' }} />
              <col style={{ width: '10%' }} />
            </colgroup>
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
                documents.map((doc) => {
                  const docId = doc.id;
                  const isProcessing = doc.status?.toLowerCase() === 'processing' || doc.status?.toLowerCase() === 'pending';
                  
                  return (
                    <React.Fragment key={docId || doc.filename}>
                      <tr>
                        <td>{doc.filename || doc.file_path || docId || 'Без названия'}</td>
                        <td>{getStatusBadge(doc.status)}</td>
                        <td>{formatDate(doc.created_at)}</td>
                        <td>
                          <button
                            type="button"
                            onClick={async (e) => {
                              e.preventDefault();
                              e.stopPropagation();
                              console.log('Delete button clicked!', { docId, doc, handleDelete: typeof handleDelete });
                              if (docId) {
                                await handleDelete(docId);
                              } else {
                                console.error('docId is missing:', doc);
                                alert('Ошибка: ID документа не найден. Проверьте консоль для деталей.');
                                setError('Ошибка: ID документа не найден');
                              }
                            }}
                            className="delete-button"
                            title={isProcessing ? 'Документ обрабатывается, удаление недоступно' : 'Удалить документ'}
                            disabled={isProcessing}
                            style={{ cursor: isProcessing ? 'not-allowed' : 'pointer' }}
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
                            <td colSpan="4" style={{ padding: '15px' }}>
                              <ProcessingIndicator document={doc} />
                            </td>
                          </tr>
                        ) : null;
                      })()}
                    </React.Fragment>
                  );
                })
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

