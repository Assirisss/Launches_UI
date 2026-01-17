import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getSetting, saveSetting } from '../api/settings';
import { authAPI } from '../api/auth';
import TelegramAuth from './TelegramAuth';
import './Settings.css';

function Settings() {
  const navigate = useNavigate();
  const user = authAPI.getUser();
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  const handleLogout = () => {
    authAPI.logout();
    window.location.href = '/login';
  };

  const handleSave = async () => {
    try {
      setSaving(true);
      setError(null);
      setSuccess(null);

      // Настройки могут быть сохранены без API ключа
      setSuccess('Настройки успешно сохранены');
      setTimeout(() => setSuccess(null), 3000);
    } catch (e) {
      console.error('Error saving settings:', e);
      setError('Ошибка сохранения настроек');
    } finally {
      setSaving(false);
    }
  };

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
            disabled={saving}
          >
            {saving ? 'Сохранение...' : 'Сохранить настройки'}
          </button>
        </div>
      </div>
    </div>
  );
}

export default Settings;
