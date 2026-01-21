import React, { useState } from 'react';
import axios from 'axios';
import './GrammarChecker.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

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
      <header className="grammar-checker-header">
        <h2>Проверка текста</h2>
        <p className="grammar-checker-subtitle">
          Профессиональная коррекция грамматики и орфографии. Совершенствуйте каждое слово.
        </p>
      </header>

      <main className="grammar-checker-content">
        {error && (
          <div className="grammar-error-message">
            {error}
          </div>
        )}

        <section className="grammar-input-section">
          <label htmlFor="grammar-text-input">Ваш текст</label>
          <textarea
            id="grammar-text-input"
            className="grammar-text-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Вставьте текст, который нужно проверить..."
            rows={10}
          />
          <button
            className="grammar-check-button"
            onClick={handleCheck}
            disabled={loading || !text.trim()}
          >
            {loading ? (
              <>
                <div className="grammar-spinner" />
                <span>Проверка...</span>
              </>
            ) : (
              <>
                <span>Проверить текст</span>
              </>
            )}
          </button>
        </section>

        {correctedText && (
          <section className="grammar-result-section">
            <div className="grammar-result-header">
              <h3>
                {hasErrors ? (
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ color: '#34c759' }}>✅</span> Исправленный вариант
                  </span>
                ) : (
                  <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <span style={{ color: '#34c759' }}>✓</span> Ошибок не обнаружено
                  </span>
                )}
              </h3>
              <div className="grammar-result-actions">
                <button
                  className="grammar-copy-button"
                  onClick={handleCopyCorrected}
                  title="Копировать в буфер обмена"
                >
                  <span>Скопировать</span>
                </button>
                <button
                  className="grammar-replace-button"
                  onClick={handleReplace}
                  title="Заменить текущий текст исправленным"
                >
                  <span>Заменить оригинал</span>
                </button>
              </div>
            </div>

            <div className="grammar-corrected-text">
              <label>Результат</label>
              <textarea
                className="grammar-corrected-textarea"
                value={correctedText}
                readOnly
                rows={10}
              />
            </div>

            {hasErrors && changes.length > 0 && (
              <div className="grammar-changes-section">
                <label>Примененные изменения</label>
                <ul className="grammar-changes-list">
                  {changes.map((change, index) => (
                    <li key={index}>{change}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

export default GrammarChecker;
