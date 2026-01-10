import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getSetting, saveSetting } from '../api/settings';
import { authAPI } from '../api/auth';
import TelegramAuth from './TelegramAuth';
import './Settings.css';

function Settings() {
  const navigate = useNavigate();
  const user = authAPI.getUser();
  const [polzaApiKey, setPolzaApiKey] = useState('');
  const [showApiKey, setShowApiKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  const handleLogout = () => {
    authAPI.logout();
    window.location.href = '/login';
  };

  // Load settings on mount
  useEffect(() => {
    const loadSettings = async () => {
      try {
        setLoading(true);
        setError(null);
        const settings = await getSetting('polza_api_key');
        if (settings && settings.api_key) {
          setPolzaApiKey(settings.api_key);
        }
      } catch (e) {
        console.error('Error loading settings:', e);
        // Don't show error for 404 - just means no settings yet
        if (e.response?.status !== 404) {
          setError('Ошибка загрузки настроек');
        }
      } finally {
        setLoading(false);
      }
    };
    loadSettings();
  }, []);

  const handleSave = async () => {
    try {
      setSaving(true);
      setError(null);
      setSuccess(null);

      // Validate API key is not empty
      if (!polzaApiKey || !polzaApiKey.trim()) {
        setError('API ключ обязателен для использования сервиса');
        setSaving(false);
        return;
      }

      await saveSetting('polza_api_key', {
        api_key: polzaApiKey
      });

      setSuccess('Настройки успешно сохранены');
      setTimeout(() => setSuccess(null), 3000);
    } catch (e) {
      console.error('Error saving settings:', e);
      setError('Ошибка сохранения настроек');
    } finally {
      setSaving(false);
    }
  };

  const maskApiKey = (key) => {
    if (!key) return '';
    if (key.length <= 8) return '*'.repeat(key.length);
    return key.slice(0, 4) + '*'.repeat(key.length - 8) + key.slice(-4);
  };

  if (loading) {
    return (
      <div className="settings-page">
        <div className="settings-loading">Загрузка настроек...</div>
      </div>
    );
  }

  return (
    <div className="settings-page">
      <div className="settings-header">
        <h1>Настройки</h1>
      </div>

      <div className="settings-content">
        {error && (
          <div className="settings-alert settings-alert-error">
            {error}
          </div>
        )}

        {success && (
          <div className="settings-alert settings-alert-success">
            {success}
          </div>
        )}

        <div className="settings-card">
          <h2>API Ключи</h2>

          <div className="settings-field">
            <label htmlFor="polza-api-key">
              Polza.ai API Key
            </label>
            <p className="settings-field-description">
              Введите ваш API ключ от сервиса polza.ai для работы с LLM моделями.
              Получить ключ можно на сайте <a href="https://polza.ai" target="_blank" rel="noopener noreferrer">polza.ai</a>
            </p>
            <div className="settings-input-group">
              <input
                id="polza-api-key"
                type={showApiKey ? 'text' : 'password'}
                value={polzaApiKey}
                onChange={(e) => setPolzaApiKey(e.target.value)}
                placeholder="sk-..."
                className="settings-input"
                required
              />
              <button
                type="button"
                className="settings-toggle-visibility"
                onClick={() => setShowApiKey(!showApiKey)}
                title={showApiKey ? 'Скрыть ключ' : 'Показать ключ'}
              >
                {showApiKey ? '🙈' : '👁️'}
              </button>
            </div>
            {!polzaApiKey && (
              <p className="settings-field-warning" style={{ color: '#dc3545', fontSize: '0.875rem', marginTop: '0.5rem' }}>
                ⚠️ API ключ обязателен. Без него сервис не будет работать.
              </p>
            )}
            {polzaApiKey && !showApiKey && (
              <p className="settings-field-hint">
                Сохраненный ключ: {maskApiKey(polzaApiKey)}
              </p>
            )}
          </div>
        </div>

        {/* Библиотека */}
        <div className="settings-card">
          <h2>Библиотека</h2>
          <p className="settings-field-description">
            Управление библиотекой книг и материалов для работы с промптами
          </p>
          <button
            className="settings-library-button"
            onClick={() => navigate('/library')}
          >
            📚 Перейти в библиотеку
          </button>
        </div>

        {/* Telegram авторизация */}
        <div className="settings-card">
          <TelegramAuth />
        </div>

        {/* Информация о пользователе */}
        <div className="settings-card">
          <h2>Профиль</h2>
          <div className="settings-user-info">
            <div className="settings-user-field">
              <label>Имя пользователя:</label>
              <span className="settings-user-value">{user?.username || 'Пользователь'}</span>
            </div>
            <div className="settings-user-field">
              <label>Роль:</label>
              <span className="settings-user-value settings-user-role">{user?.role || 'user'}</span>
            </div>
          </div>
          <button
            className="settings-logout-button"
            onClick={handleLogout}
          >
            🚪 Выйти из аккаунта
          </button>
        </div>

        <div className="settings-actions">
          <button
            className="settings-save-button"
            onClick={handleSave}
            disabled={saving || !polzaApiKey || !polzaApiKey.trim()}
          >
            {saving ? 'Сохранение...' : 'Сохранить настройки'}
          </button>
          {(!polzaApiKey || !polzaApiKey.trim()) && (
            <p style={{ color: '#dc3545', fontSize: '0.875rem', marginTop: '0.5rem' }}>
              Введите API ключ для сохранения
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

export default Settings;
