import React, { useState, useCallback, useEffect } from 'react'
import axios from 'axios'
import './BookUploader.css'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const UPLOAD_STAGES = {
  IDLE: 'idle',
  PREPARING: 'preparing',
  CHUNKING: 'chunking',
  EMBEDDING: 'embedding',
  UPLOADING: 'uploading',
  SUCCESS: 'success',
  ERROR: 'error'
}

const STAGE_LABELS = {
  [UPLOAD_STAGES.IDLE]: 'Готов к загрузке в Qdrant',
  [UPLOAD_STAGES.PREPARING]: 'Подготовка файла...',
  [UPLOAD_STAGES.CHUNKING]: 'Разбиение на чанки...',
  [UPLOAD_STAGES.EMBEDDING]: 'Векторизация...',
  [UPLOAD_STAGES.UPLOADING]: 'Загрузка в Qdrant...',
  [UPLOAD_STAGES.SUCCESS]: 'Загрузка в Qdrant завершена успешно!',
  [UPLOAD_STAGES.ERROR]: 'Ошибка загрузки'
}

function OfferBookUploader() {
  const [file, setFile] = useState(null)
  const [title, setTitle] = useState('')
  const [stage, setStage] = useState(UPLOAD_STAGES.IDLE)
  const [progress, setProgress] = useState(0)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [dragActive, setDragActive] = useState(false)
  const [books, setBooks] = useState([])
  const [loadingBooks, setLoadingBooks] = useState(false)

  const handleDrag = useCallback((e) => {
    e.preventDefault()
    e.stopPropagation()
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true)
    } else if (e.type === 'dragleave') {
      setDragActive(false)
    }
  }, [])

  const handleDrop = useCallback((e) => {
    e.preventDefault()
    e.stopPropagation()
    setDragActive(false)

    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0])
    }
  }, [])

  const handleFileSelect = (selectedFile) => {
    if (selectedFile) {
      setFile(selectedFile)
      setError(null)
      setResult(null)
      setStage(UPLOAD_STAGES.IDLE)
      setProgress(0)
      
      // Auto-fill title from filename if empty
      if (!title && selectedFile.name) {
        const nameWithoutExt = selectedFile.name.replace(/\.[^/.]+$/, '')
        setTitle(nameWithoutExt)
      }
    }
  }

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      handleFileSelect(e.target.files[0])
    }
  }

  const uploadFile = async () => {
    if (!file) {
      setError('Пожалуйста, выберите файл')
      return
    }

    setError(null)
    setResult(null)
    setProgress(0)

    const formData = new FormData()
    formData.append('file', file)
    if (title) {
      formData.append('title', title)
    }

    try {
      // Сразу обновляем UI, чтобы показать, что загрузка началась
      setStage(UPLOAD_STAGES.PREPARING)
      setProgress(5)
      
      // Даем браузеру время обновить UI перед началом запроса
      await new Promise(resolve => setTimeout(resolve, 50))

      // Actual upload - начинаем реальный запрос
      setStage(UPLOAD_STAGES.UPLOADING)
      setProgress(10)

      const response = await axios.post(
        `${API_BASE_URL}/offers/upload-file`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total) {
              // Реальный прогресс загрузки файла (10-90%)
              const uploadProgress = Math.round(
                (progressEvent.loaded * 80) / progressEvent.total
              )
              setProgress(10 + uploadProgress)
              
              // Обновляем этап в зависимости от прогресса
              if (uploadProgress < 30) {
                setStage(UPLOAD_STAGES.CHUNKING)
              } else if (uploadProgress < 60) {
                setStage(UPLOAD_STAGES.EMBEDDING)
              } else {
                setStage(UPLOAD_STAGES.UPLOADING)
              }
            } else {
              // Если total неизвестен, просто увеличиваем прогресс постепенно
              setProgress(prev => Math.min(prev + 5, 90))
            }
          },
          timeout: 300000, // 5 minutes timeout
        }
      )

      // Финальный этап - обработка завершена
      setProgress(95)
      setStage(UPLOAD_STAGES.UPLOADING)
      
      // Небольшая задержка для визуального эффекта завершения
      await new Promise(resolve => setTimeout(resolve, 200))
      
      setProgress(100)
      setStage(UPLOAD_STAGES.SUCCESS)
      setResult(response.data)
      // Обновляем список книг после успешной загрузки
      await loadBooks()
    } catch (err) {
      setStage(UPLOAD_STAGES.ERROR)
      setProgress(0)
      
      // Более детальная обработка ошибок
      let errorMessage = 'Неизвестная ошибка'
      
      if (err.code === 'ERR_NETWORK' || err.message?.includes('Network Error')) {
        errorMessage = 'Ошибка сети. Проверьте подключение к серверу.'
      } else if (err.code === 'ECONNREFUSED' || err.message?.includes('CONNECTION_REFUSED')) {
        errorMessage = 'Сервер недоступен. Убедитесь, что сервер запущен на ' + API_BASE_URL
      } else if (err.response) {
        // Сервер ответил с ошибкой
        errorMessage = err.response.data?.detail || err.response.data?.message || `Ошибка сервера: ${err.response.status}`
      } else if (err.message) {
        errorMessage = err.message
      }
      
      setError(errorMessage)
      console.error('Upload error:', err)
      console.error('Error details:', {
        code: err.code,
        message: err.message,
        response: err.response?.data,
        status: err.response?.status
      })
    }
  }

  const reset = () => {
    setFile(null)
    setTitle('')
    setStage(UPLOAD_STAGES.IDLE)
    setProgress(0)
    setResult(null)
    setError(null)
  }

  const getFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes'
    const k = 1024
    const sizes = ['Bytes', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i]
  }

  const loadBooks = useCallback(async () => {
    setLoadingBooks(true)
    console.log('[loadOfferBooks] Starting to load books...')
    try {
      console.log('[loadOfferBooks] Making request to:', `${API_BASE_URL}/offers/list`)
      const startTime = Date.now()
      const response = await axios.get(`${API_BASE_URL}/offers/list`, {
        timeout: 30000 // 30 секунд таймаут
      })
      const duration = Date.now() - startTime
      console.log(`[loadOfferBooks] Response received in ${duration}ms`)
      console.log('[loadOfferBooks] Response status:', response.status)
      console.log('[loadOfferBooks] Response data:', response.data)
      console.log('[loadOfferBooks] Books array:', response.data?.books)
      console.log('[loadOfferBooks] Books count:', response.data?.books?.length || 0)
      
      const booksArray = response.data?.books || []
      console.log('[loadOfferBooks] Setting books state with', booksArray.length, 'books')
      setBooks(booksArray)
      console.log('[loadOfferBooks] Books state updated')
    } catch (err) {
      console.error('[loadOfferBooks] Error loading books:', err)
      console.error('[loadOfferBooks] Error type:', err.constructor.name)
      console.error('[loadOfferBooks] Error message:', err.message)
      console.error('[loadOfferBooks] Error response:', err.response)
      console.error('[loadOfferBooks] Error response data:', err.response?.data)
      console.error('[loadOfferBooks] Error response status:', err.response?.status)
      // Не показываем ошибку пользователю, просто пустой список
      setBooks([])
    } finally {
      console.log('[loadOfferBooks] Setting loadingBooks to false')
      setLoadingBooks(false)
    }
  }, [])

  useEffect(() => {
    loadBooks()
  }, [loadBooks])

  // Обновляем список книг после успешной загрузки
  useEffect(() => {
    if (stage === UPLOAD_STAGES.SUCCESS) {
      loadBooks()
    }
  }, [stage, loadBooks])

  const handleDeleteBook = useCallback(async (bookId) => {
    if (!bookId) {
      setError('Ошибка: ID книги не найден')
      return
    }

    console.log('Deleting offer book:', bookId)
    
    try {
      const response = await axios.delete(`${API_BASE_URL}/offers/${bookId}`)
      console.log('Delete offer book response:', response.data)
      
      // Удаляем книгу из списка сразу (оптимистичное обновление)
      setBooks(prevBooks => prevBooks.filter(book => book.book_id !== bookId))
      
      // Показываем сообщение об успехе
      setResult({
        message: `Книга удалена успешно. Удалено чанков: ${response.data.deleted_chunks || 0}`,
        book_id: bookId
      })
    } catch (err) {
      console.error('Error deleting offer book:', err)
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка удаления книги'
      setError(errorMsg)
      
      // При ошибке перезагружаем список книг
      loadBooks()
    }
  }, [loadBooks])

  return (
    <div className="book-uploader">
      <div className="upload-section">
        <div
          className={`file-drop-zone ${dragActive ? 'drag-active' : ''} ${
            file ? 'has-file' : ''
          }`}
          onDragEnter={handleDrag}
          onDragLeave={handleDrag}
          onDragOver={handleDrag}
          onDrop={handleDrop}
        >
          <input
            type="file"
            id="file-input"
            accept=".pdf,.txt,.md,.text"
            onChange={handleFileChange}
            style={{ display: 'none' }}
          />
          <label htmlFor="file-input" className="file-input-label">
            {file ? (
              <div className="file-info">
                <span className="file-icon">📄</span>
                <div className="file-details">
                  <div className="file-name">{file.name}</div>
                  <div className="file-size">{getFileSize(file.size)}</div>
                </div>
                <button
                  className="remove-file-btn"
                  onClick={(e) => {
                    e.stopPropagation()
                    setFile(null)
                  }}
                >
                  ✕
                </button>
              </div>
            ) : (
              <div className="drop-zone-content">
                <div className="drop-icon">📁</div>
                <p className="drop-text">
                  Перетащите файл сюда или нажмите для выбора
                </p>
                <p className="drop-hint">
                  Поддерживаются: PDF, TXT, MD
                </p>
              </div>
            )}
          </label>
        </div>

        <div className="title-input-section">
          <label htmlFor="title-input">Название книги (опционально):</label>
          <input
            id="title-input"
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Автоматически из имени файла"
            disabled={stage !== UPLOAD_STAGES.IDLE}
          />
        </div>

        <div className="upload-actions">
          <button
            className="upload-btn"
            onClick={uploadFile}
            disabled={!file || stage !== UPLOAD_STAGES.IDLE}
          >
            {stage === UPLOAD_STAGES.IDLE ? 'Загрузить в Qdrant' : 'Загрузка...'}
          </button>
          {(stage === UPLOAD_STAGES.SUCCESS || stage === UPLOAD_STAGES.ERROR) && (
            <button className="reset-btn" onClick={reset}>
              Загрузить другую книгу
            </button>
          )}
        </div>
      </div>

      {(stage !== UPLOAD_STAGES.IDLE || error || result) && (
        <div className="status-section">
          <div className={`status-card ${stage}`}>
            <div className="status-header">
              <span className="status-icon">
                {stage === UPLOAD_STAGES.SUCCESS && '✓'}
                {stage === UPLOAD_STAGES.ERROR && '✗'}
                {(stage === UPLOAD_STAGES.PREPARING ||
                  stage === UPLOAD_STAGES.CHUNKING ||
                  stage === UPLOAD_STAGES.EMBEDDING ||
                  stage === UPLOAD_STAGES.UPLOADING) && '⏳'}
              </span>
              <h3>{STAGE_LABELS[stage]}</h3>
            </div>

            {(stage === UPLOAD_STAGES.PREPARING ||
              stage === UPLOAD_STAGES.CHUNKING ||
              stage === UPLOAD_STAGES.EMBEDDING ||
              stage === UPLOAD_STAGES.UPLOADING) && (
              <div className="progress-container">
                <div className="progress-bar">
                  <div
                    className="progress-fill"
                    style={{ width: `${progress}%` }}
                  />
                </div>
                <div className="progress-text">{Math.round(progress)}%</div>
              </div>
            )}

            {error && (
              <div className="error-message">
                <p>{error}</p>
              </div>
            )}

            {result && (
              <div className="success-details">
                <div className="detail-row">
                  <span className="detail-label">ID книги:</span>
                  <span className="detail-value">{result.book_id}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Название:</span>
                  <span className="detail-value">{result.title}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Чанков создано:</span>
                  <span className="detail-value">{result.chunks_count}</span>
                </div>
                <div className="detail-row">
                  <span className="detail-label">Загружено в БД:</span>
                  <span className="detail-value">{result.inserted_count}</span>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Список книг в библиотеке */}
      <div className="books-library-section">
        <h3 className="library-title">📚 Библиотека книг для офферов в Qdrant</h3>
        {loadingBooks ? (
          <div className="loading-books">Загрузка списка книг...</div>
        ) : books.length === 0 ? (
          <div className="empty-library">
            <p>Библиотека пуста. Загрузите первую книгу.</p>
          </div>
        ) : (
          <div className="books-grid">
            {books.map((book) => (
              <div key={book.book_id} className="book-card">
                <div className="book-card-header">
                  <span className="book-icon">📖</span>
                  <h4 className="book-title">{book.book_title || 'Без названия'}</h4>
                  <button
                    onClick={() => handleDeleteBook(book.book_id)}
                    className="book-delete-button"
                    title="Удалить книгу"
                  >
                    🗑️
                  </button>
                </div>
                <div className="book-card-details">
                  <div className="book-detail">
                    <span className="book-detail-label">ID:</span>
                    <span className="book-detail-value">{book.book_id}</span>
                  </div>
                  <div className="book-detail">
                    <span className="book-detail-label">Чанков:</span>
                    <span className="book-detail-value">{book.chunks_count}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export default OfferBookUploader

