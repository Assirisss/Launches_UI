import React, { useState } from 'react';
import axios from 'axios';
import './GrammarChecker.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function GrammarChecker() {
  const [text, setText] = useState('');
  const [correctedText, setCorrectedText] = useState('');
  const [changes, setChanges] = useState([]);
  const [hasErrors, setHasErrors] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleCheck = async () => {
    if (!text.trim()) {
      setError('Введите текст для проверки');
      return;
    }

    setLoading(true);
    setError(null);
    setCorrectedText('');
    setChanges([]);
    setHasErrors(false);

    try {
      const response = await axios.post(`${API_BASE_URL}/api/v1/grammar/check`, {
        text: text
      });

      setCorrectedText(response.data.corrected_text);
      setChanges(response.data.changes || []);
      setHasErrors(response.data.has_errors);
    } catch (err) {
      console.error('Error checking grammar:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка при проверке грамматики';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleCopyCorrected = () => {
    if (correctedText) {
      navigator.clipboard.writeText(correctedText);
    }
  };

  const handleReplace = () => {
    if (correctedText) {
      setText(correctedText);
      setCorrectedText('');
      setChanges([]);
      setHasErrors(false);
    }
  };

  return (
    <div className="grammar-checker-container">
      <div className="grammar-checker-header">
        <h2>📝 Проверка грамматики и орфографии</h2>
        <p className="grammar-checker-subtitle">
          Проверьте текст на орфографические и грамматические ошибки с помощью YandexGPT-5.1-Pro
        </p>
      </div>

      <div className="grammar-checker-content">
        {error && (
          <div className="grammar-error-message">
            {error}
          </div>
        )}

        <div className="grammar-input-section">
          <label htmlFor="grammar-text-input">Введите текст для проверки:</label>
          <textarea
            id="grammar-text-input"
            className="grammar-text-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Вставьте текст, который нужно проверить на орфографические и грамматические ошибки..."
            rows={15}
          />
          <button
            className="grammar-check-button"
            onClick={handleCheck}
            disabled={loading || !text.trim()}
          >
            {loading ? 'Проверяю...' : '🔍 Проверить грамматику'}
          </button>
        </div>

        {correctedText && (
          <div className="grammar-result-section">
            <div className="grammar-result-header">
              <h3>
                {hasErrors ? '✅ Текст исправлен' : '✓ Ошибок не обнаружено'}
              </h3>
              <div className="grammar-result-actions">
                <button
                  className="grammar-copy-button"
                  onClick={handleCopyCorrected}
                  title="Копировать исправленный текст"
                >
                  📋 Копировать
                </button>
                <button
                  className="grammar-replace-button"
                  onClick={handleReplace}
                  title="Заменить исходный текст исправленным"
                >
                  🔄 Заменить
                </button>
              </div>
            </div>

            <div className="grammar-corrected-text">
              <label>Исправленный текст:</label>
              <textarea
                className="grammar-corrected-textarea"
                value={correctedText}
                readOnly
                rows={15}
              />
            </div>

            {hasErrors && changes.length > 0 && (
              <div className="grammar-changes-section">
                <label>Список изменений:</label>
                <ul className="grammar-changes-list">
                  {changes.map((change, index) => (
                    <li key={index}>{change}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default GrammarChecker;


