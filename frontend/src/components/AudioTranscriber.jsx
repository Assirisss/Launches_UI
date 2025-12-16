import React, { useState, useRef } from 'react';
import axios from 'axios';
import './AudioTranscriber.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const CHUNK_SIZE = 10 * 1024 * 1024; // 10MB

function AudioTranscriber() {
  const [file, setFile] = useState(null);
  const [transcriptionParts, setTranscriptionParts] = useState([]); // Массив частей транскрипции
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [progressText, setProgressText] = useState('');
  const [error, setError] = useState(null);
  const [logs, setLogs] = useState([]);
  const [fileParts, setFileParts] = useState([]); // Информация о частях файла
  const fileInputRef = useRef(null);

  const addLog = (message, type = 'info') => {
    const timestamp = new Date().toLocaleTimeString('ru-RU');
    setLogs(prev => [...prev, { timestamp, message, type }]);
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      // Проверяем тип файла
      const allowedTypes = ['audio/mpeg', 'audio/mp3', 'audio/wav', 'audio/ogg', 'audio/m4a', 'audio/webm', 'video/mp4', 'video/webm'];
      if (!allowedTypes.includes(selectedFile.type) && !selectedFile.name.match(/\.(mp3|wav|ogg|m4a|webm|mp4)$/i)) {
        setError('Неподдерживаемый формат файла. Используйте MP3, WAV, OGG, M4A или MP4.');
        return;
      }

      setFile(selectedFile);
      setError(null);
      setTranscriptionParts([]);
      setFileParts([]);
      setLogs([]);
      setProgress(0);
      setProgressText('');

      const fileSizeMB = selectedFile.size / (1024 * 1024);
      // Инициализируем пустой массив частей - они будут созданы при транскрибации
      setFileParts([]);
      addLog(`Файл выбран: ${selectedFile.name} (${fileSizeMB.toFixed(2)} MB)`, 'info');
      if (fileSizeMB > 10) {
        addLog(`Файл будет автоматически разбит на части при транскрибации`, 'info');
      }

      console.log('File selected:', selectedFile.name, selectedFile.size);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const droppedFile = e.dataTransfer.files[0];
    if (droppedFile) {
      handleFileChange({ target: { files: [droppedFile] } });
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
  };

  const transcribePart = async (chunkData, partIndex, totalParts) => {
    try {
      // Обновляем состояние части
      setFileParts(prev => prev.map((p, idx) => 
        idx === partIndex ? { ...p, loading: true, error: null } : p
      ));

      addLog(`Обработка части ${chunkData.index}/${totalParts}...`, 'info');

      // Конвертируем base64 обратно в blob
      const binaryString = atob(chunkData.data);
      const bytes = new Uint8Array(binaryString.length);
      for (let i = 0; i < binaryString.length; i++) {
        bytes[i] = binaryString.charCodeAt(i);
      }
      const blob = new Blob([bytes]);
      
      // Нормализуем расширение файла (добавляем точку, если её нет)
      let fileExtension = chunkData.extension || '.mp3';
      if (!fileExtension.startsWith('.')) {
        fileExtension = '.' + fileExtension;
      }
      
      // Проверяем размер части
      const chunkSizeMB = chunkData.size / (1024 * 1024);
      if (chunkSizeMB > 15) {
        throw new Error(`Часть ${chunkData.index} слишком большая: ${chunkSizeMB.toFixed(2)} MB (максимум: 15 MB)`);
      }
      
      // Определяем правильный MIME type на основе расширения
      const mimeTypeMap = {
        '.mp3': 'audio/mpeg',
        '.wav': 'audio/wav',
        '.ogg': 'audio/ogg',
        '.m4a': 'audio/m4a',
        '.webm': 'audio/webm',
        '.mp4': 'video/mp4',
        '.mpeg': 'audio/mpeg',
        '.mpga': 'audio/mpeg',
      };
      const mimeType = mimeTypeMap[fileExtension] || 'audio/mpeg';
      const partFile = new File([blob], `chunk_${chunkData.index}${fileExtension}`, { 
        type: mimeType
      });
      
      addLog(`Отправка части ${chunkData.index}: ${chunkSizeMB.toFixed(2)} MB, формат: ${fileExtension}`, 'info');

      const formData = new FormData();
      formData.append('file', partFile);

      const response = await axios.post(
        `${API_BASE_URL}/api/v1/transcribe`,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
        }
      );

      if (response.data && response.data.transcription) {
        // Обновляем состояние части с результатом
        setFileParts(prev => prev.map((p, idx) => 
          idx === partIndex ? { 
            ...p, 
            loading: false, 
            transcription: response.data.transcription,
            error: null
          } : p
        ));

        // Обновляем массив частей транскрипции
        setTranscriptionParts(prev => {
          const newParts = [...prev];
          newParts[partIndex] = {
            index: chunkData.index,
            text: response.data.transcription,
            size: response.data.transcription.length,
          };
          return newParts;
        });

        addLog(`Часть ${chunkData.index}/${totalParts} обработана (${response.data.transcription.length} символов)`, 'success');
      } else {
        throw new Error('Ответ от сервера не содержит транскрипции');
      }
    } catch (err) {
      const errorMessage = err.response?.data?.detail || err.response?.data?.message || err.message || 'Ошибка при транскрибации';
      
      // Детальное логирование ошибки
      console.error(`Ошибка транскрипции части ${chunkData.index}:`, {
        error: err,
        response: err.response?.data,
        status: err.response?.status,
        chunkData: {
          index: chunkData.index,
          size: chunkData.size,
          extension: chunkData.extension,
          hasData: !!chunkData.data,
          dataLength: chunkData.data?.length
        }
      });
      
      setFileParts(prev => prev.map((p, idx) => 
        idx === partIndex ? { ...p, loading: false, error: errorMessage } : p
      ));

      addLog(`Ошибка при обработке части ${chunkData.index}: ${errorMessage}`, 'error');
      throw err;
    }
  };

  const transcribe = async () => {
    if (!file) {
      setError('Выберите аудио файл');
      return;
    }

    setLoading(true);
    setError(null);
    setTranscriptionParts([]);
    setProgress(0);
    setProgressText('Подготовка файла...');
    setLogs([]);

    addLog('Начало транскрибации...', 'info');
    addLog(`Файл: ${file.name}`, 'info');

    try {
      // Если файл больше 10MB, разбиваем на части с помощью ffmpeg
      const fileSizeMB = file.size / (1024 * 1024);
      let chunks = [];
      
      if (fileSizeMB > 10) {
        setProgress(5);
        setProgressText('Разбиение файла на части...');
        addLog(`Файл большой (${fileSizeMB.toFixed(2)} MB), разбиваем на части...`, 'info');
        
        const formData = new FormData();
        formData.append('file', file);
        // chunk_duration не указываем - сервер использует адаптивную стратегию
        
        const splitResponse = await axios.post(
          `${API_BASE_URL}/api/v1/transcribe/split`,
          formData,
          {
            headers: {
              'Content-Type': 'multipart/form-data',
            },
          }
        );
        
        chunks = splitResponse.data.chunks;
        addLog(`Файл разбит на ${chunks.length} частей`, 'success');
        
        // Инициализируем состояние частей
        const parts = chunks.map(chunk => ({
          index: chunk.index,
          start: 0,
          end: chunk.size,
          size: chunk.size,
          transcription: '',
          loading: false,
          error: null,
        }));
        setFileParts(parts);
      } else {
        // Файл маленький, обрабатываем целиком
        chunks = [{
          index: 1,
          data: null, // Будем отправлять оригинальный файл
          size: file.size,
          extension: file.name.split('.').pop()
        }];
        setFileParts([{
          index: 1,
          start: 0,
          end: file.size,
          size: file.size,
          transcription: '',
          loading: false,
          error: null,
        }]);
      }

      // Обрабатываем каждую часть последовательно
      for (let i = 0; i < chunks.length; i++) {
        const chunk = chunks[i];
        const partProgress = ((i + 1) / chunks.length) * 100;
        
        setProgress(Math.round(5 + (partProgress * 0.9))); // 5% на разбиение, 90% на обработку
        setProgressText(`Обработка части ${i + 1}/${chunks.length}...`);

        try {
          if (chunk.data) {
            // Это часть из разбиения
            await transcribePart(chunk, i, chunks.length);
          } else {
          // Это оригинальный файл (маленький)
          const formData = new FormData();
          formData.append('file', file);
          
          const response = await axios.post(
            `${API_BASE_URL}/api/v1/transcribe`,
            formData,
            {
              headers: {
                'Content-Type': 'multipart/form-data',
              },
            }
          );
          
          if (response.data && response.data.transcription) {
            setFileParts(prev => prev.map((p, idx) => 
              idx === i ? { 
                ...p, 
                loading: false, 
                transcription: response.data.transcription,
                error: null
              } : p
            ));
            
            setTranscriptionParts(prev => {
              const newParts = [...prev];
              newParts[i] = {
                index: 1,
                text: response.data.transcription,
                size: response.data.transcription.length,
              };
              return newParts;
            });
            
            addLog(`Транскрибация завершена (${response.data.transcription.length} символов)`, 'success');
          }
        }
        } catch (partError) {
          // Ошибка при обработке части, но продолжаем обработку остальных
          const errorMessage = partError.response?.data?.detail || partError.message || 'Ошибка при транскрибации части';
          addLog(`Ошибка при обработке части ${i + 1}: ${errorMessage}`, 'error');
          setFileParts(prev => prev.map((p, idx) => 
            idx === i ? { ...p, loading: false, error: errorMessage } : p
          ));
          // Не прерываем цикл, продолжаем обработку остальных частей
        }
      }

      // Проверяем, есть ли успешно обработанные части
      const currentParts = fileParts;
      const successfulParts = currentParts.filter(p => p.transcription && !p.error);
      if (successfulParts.length === 0) {
        throw new Error('Не удалось обработать ни одну часть файла');
      }

      setProgress(100);
      setProgressText('Готово!');
      addLog(`Обработано ${successfulParts.length}/${chunks.length} частей успешно`, successfulParts.length === chunks.length ? 'success' : 'warning');
    } catch (err) {
      console.error('Transcription error:', err);
      const errorMessage = err.response?.data?.detail || err.response?.data?.message || err.message || 'Ошибка при транскрибации';
      setError(`Ошибка: ${errorMessage}`);
      setProgress(0);
      setProgressText('');
    } finally {
      setLoading(false);
    }
  };

  const downloadPart = (partIndex) => {
    const part = transcriptionParts[partIndex];
    if (!part || !part.text) return;

    const blob = new Blob([part.text], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `transcription_${file?.name?.replace(/\.[^/.]+$/, '') || 'audio'}_part${part.index}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    addLog(`Часть ${part.index} скачана`, 'success');
  };

  const copyPart = async (partIndex) => {
    const part = transcriptionParts[partIndex];
    if (!part || !part.text) return;

    try {
      await navigator.clipboard.writeText(part.text);
      addLog(`Часть ${part.index} скопирована в буфер обмена`, 'success');
    } catch (err) {
      addLog(`Ошибка при копировании части ${part.index}`, 'error');
    }
  };

  const downloadAll = () => {
    const sortedParts = [...transcriptionParts].sort((a, b) => a.index - b.index);
    const allText = sortedParts
      .map((p, idx) => `--- Часть ${p.index} ---\n\n${p.text}`)
      .join('\n\n\n');

    const blob = new Blob([allText], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `transcription_${file?.name?.replace(/\.[^/.]+$/, '') || 'audio'}_all.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    addLog('Все части скачаны', 'success');
  };

  const copyAll = async () => {
    const allText = transcriptionParts
      .sort((a, b) => a.index - b.index)
      .map(p => p.text)
      .join('\n\n');

    try {
      await navigator.clipboard.writeText(allText);
      addLog('Все части скопированы в буфер обмена', 'success');
    } catch (err) {
      addLog('Ошибка при копировании', 'error');
    }
  };

  const resetForm = () => {
    setFile(null);
    setTranscriptionParts([]);
    setFileParts([]);
    setError(null);
    setProgress(0);
    setProgressText('');
    setLogs([]);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const hasCompletedParts = transcriptionParts.length > 0 && transcriptionParts.every(p => p.text);

  return (
    <div className="audio-transcriber">
      <h2>🎙️ Транскрибация аудио</h2>
      <p className="subtitle">Преобразуйте аудио в текст с помощью AI</p>

      {/* Зона загрузки файла */}
      <div 
        className={`upload-zone ${file ? 'has-file' : ''} ${loading ? 'disabled' : ''}`}
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onClick={() => !loading && fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="audio/*,video/mp4,video/webm"
          onChange={handleFileChange}
          disabled={loading}
          style={{ display: 'none' }}
        />
        
        {file ? (
          <div className="file-info">
            <span className="file-icon">🎵</span>
            <div className="file-details">
              <span className="file-name">{file.name}</span>
              <span className="file-size">{(file.size / 1024 / 1024).toFixed(2)} MB</span>
              {fileParts.length > 1 && (
                <span className="file-parts">Разделено на {fileParts.length} частей</span>
              )}
            </div>
            {!loading && (
              <button className="remove-file" onClick={(e) => { e.stopPropagation(); resetForm(); }}>
                ✕
              </button>
            )}
          </div>
        ) : (
          <div className="upload-placeholder">
            <span className="upload-icon">📁</span>
            <p>Перетащите аудио файл сюда или нажмите для выбора</p>
            <span className="upload-hint">Поддерживаются: MP3, WAV, OGG, M4A, MP4 (файлы больше 10MB будут разбиты на части)</span>
          </div>
        )}
      </div>

      {/* Прогресс бар */}
      {loading && (
        <div className="progress-section">
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${progress}%` }}></div>
          </div>
          <div className="progress-info">
            <span className="progress-text">{progressText}</span>
            <span className="progress-percent">{progress}%</span>
          </div>
        </div>
      )}

      {/* Кнопки управления */}
      <div className="controls">
        <button 
          className="btn-primary"
          onClick={transcribe}
          disabled={!file || loading}
        >
          {loading ? '⏳ Транскрибирую...' : '🎤 Транскрибировать'}
        </button>
        
        {hasCompletedParts && (
          <>
            <button className="btn-secondary" onClick={downloadAll}>
              📥 Скачать все части
            </button>
            <button className="btn-secondary" onClick={copyAll}>
              📋 Копировать все
            </button>
          </>
        )}
      </div>

      {/* Ошибка */}
      {error && (
        <div className="error-message">
          ⚠️ {error}
        </div>
      )}

      {/* Результаты по частям */}
      {fileParts.length > 0 && (
        <div className="parts-section">
          <h3>📋 Части файла</h3>
          <div className="parts-list">
            {fileParts.map((part, index) => {
              const transcriptionPart = transcriptionParts.find(p => p.index === part.index);
              const hasTranscription = transcriptionPart && transcriptionPart.text;
              
              return (
                <div key={index} className={`part-item ${hasTranscription ? 'completed' : ''} ${part.loading ? 'loading' : ''} ${part.error ? 'error' : ''}`}>
                  <div className="part-header">
                    <span className="part-number">Часть {part.index}</span>
                    <span className="part-size">{(part.size / 1024 / 1024).toFixed(2)} MB</span>
                    {part.loading && <span className="part-status">⏳ Обработка...</span>}
                    {part.error && <span className="part-status error">❌ Ошибка</span>}
                    {hasTranscription && <span className="part-status success">✅ Готово</span>}
                  </div>
                  
                  {hasTranscription && (
                    <div className="part-actions">
                      <button 
                        className="btn-part" 
                        onClick={() => downloadPart(index)}
                        title="Скачать эту часть"
                      >
                        📥 Скачать
                      </button>
                      <button 
                        className="btn-part" 
                        onClick={() => copyPart(index)}
                        title="Копировать эту часть"
                      >
                        📋 Копировать
                      </button>
                      <span className="part-text-length">
                        {transcriptionPart.text.length} символов
                      </span>
                    </div>
                  )}
                  
                  {part.error && (
                    <div className="part-error-message">
                      {part.error}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Логи */}
      {logs.length > 0 && (
        <div className="logs-section">
          <h4>📋 Лог операций</h4>
          <div className="logs-container">
            {logs.map((log, index) => (
              <div key={index} className={`log-entry log-${log.type}`}>
                <span className="log-time">[{log.timestamp}]</span>
                <span className="log-message">{log.message}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default AudioTranscriber;
