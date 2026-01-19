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

  // Password change states
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [changingPassword, setChangingPassword] = useState(false);

  const handleLogout = () => {
    authAPI.logout();
    window.location.href = '/login';
  };

  const handleChangePassword = async () => {
    try {
      setChangingPassword(true);
      setError(null);
      setSuccess(null);

      // Validate inputs
      if (!oldPassword || !newPassword) {
        setError('Пожалуйста, заполните все поля');
        return;
      }

      if (newPassword.length < 6) {
        setError('Новый пароль должен содержать минимум 6 символов');
        return;
      }

      // Call API to change password
      await authAPI.changePassword(oldPassword, newPassword);

      // Clear password fields
      setOldPassword('');
      setNewPassword('');

      setSuccess('Пароль успешно изменен');
      setTimeout(() => setSuccess(null), 3000);
    } catch (e) {
      console.error('Error changing password:', e);
      if (e.response?.data?.detail) {
        setError(e.response.data.detail);
      } else {
        setError('Ошибка изменения пароля');
      }
    } finally {
      setChangingPassword(false);
    }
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

        {/* Смена пароля */}
        <div className="settings-card">
          <h2>Смена пароля</h2>
          <p className="settings-field-description">
            Измените свой пароль для входа в систему
          </p>
          <div className="settings-password-form">
            <div className="settings-form-group">
              <label htmlFor="old-password">Старый пароль:</label>
              <input
                id="old-password"
                type="password"
                className="settings-input"
                value={oldPassword}
                onChange={(e) => setOldPassword(e.target.value)}
                placeholder="Введите текущий пароль"
                disabled={changingPassword}
              />
            </div>
            <div className="settings-form-group">
              <label htmlFor="new-password">Новый пароль:</label>
              <input
                id="new-password"
                type="password"
                className="settings-input"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Введите новый пароль (мин. 6 символов)"
                disabled={changingPassword}
              />
            </div>
            <button
              className="settings-change-password-button"
              onClick={handleChangePassword}
              disabled={changingPassword || !oldPassword || !newPassword}
            >
              {changingPassword ? 'Сохранение...' : 'Сохранить пароль'}
            </button>
          </div>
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
