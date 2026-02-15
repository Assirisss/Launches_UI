import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getSetting, saveSetting } from '../api/settings';
import { authAPI } from '../api/auth';
import groupsAPI from '../api/groups';
import TelegramAuth from './TelegramAuth';
import './Settings.css';

function Settings() {
  const navigate = useNavigate();
  const user = authAPI.getUser();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  // Password change states
  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [changingPassword, setChangingPassword] = useState(false);

  // Group states
  const [groupInfo, setGroupInfo] = useState(null);
  const [inviteCode, setInviteCode] = useState('');
  const [joiningGroup, setJoiningGroup] = useState(false);
  const [leavingGroup, setLeavingGroup] = useState(false);
  const [groupLoading, setGroupLoading] = useState(true);

  useEffect(() => {
    loadGroupInfo();
  }, []);

  const loadGroupInfo = async () => {
    try {
      setGroupLoading(true);
      const data = await groupsAPI.getMyGroup();
      setGroupInfo(data);
    } catch (e) {
      // No group is fine
    } finally {
      setGroupLoading(false);
    }
  };

  const handleJoinGroup = async () => {
    if (!inviteCode.trim()) {
      setError('Введите инвайт-код');
      return;
    }
    try {
      setJoiningGroup(true);
      setError(null);
      const result = await groupsAPI.joinGroup(inviteCode.trim());
      setGroupInfo(result.group);
      setInviteCode('');
      setSuccess(result.message);
      setTimeout(() => setSuccess(null), 3000);
      // Refresh user data to update group_id
      await authAPI.refreshUser();
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка присоединения к группе');
    } finally {
      setJoiningGroup(false);
    }
  };

  const handleLeaveGroup = async () => {
    if (!window.confirm('Вы уверены, что хотите покинуть группу?')) return;
    try {
      setLeavingGroup(true);
      setError(null);
      await groupsAPI.leaveGroup();
      setGroupInfo(null);
      setSuccess('Вы покинули группу');
      setTimeout(() => setSuccess(null), 3000);
      // Refresh user data
      await authAPI.refreshUser();
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка при выходе из группы');
    } finally {
      setLeavingGroup(false);
    }
  };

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

        {/* Группа */}
        <div className="settings-card">
          <h2>Группа</h2>
          {groupLoading ? (
            <p className="settings-field-description">Загрузка...</p>
          ) : groupInfo ? (
            <>
              <p className="settings-field-description">
                Вы состоите в группе <strong>{groupInfo.name}</strong>
              </p>
              <button
                className="settings-logout-button"
                onClick={handleLeaveGroup}
                disabled={leavingGroup}
                style={{ marginTop: '8px' }}
              >
                {leavingGroup ? 'Выход...' : 'Покинуть группу'}
              </button>
            </>
          ) : (
            <>
              <p className="settings-field-description">
                Введите инвайт-код, чтобы присоединиться к группе
              </p>
              <div className="settings-password-form">
                <div className="settings-form-group">
                  <label htmlFor="invite-code">Инвайт-код:</label>
                  <input
                    id="invite-code"
                    type="text"
                    className="settings-input"
                    value={inviteCode}
                    onChange={(e) => setInviteCode(e.target.value.toUpperCase())}
                    placeholder="Например: AB12CD34"
                    disabled={joiningGroup}
                    style={{ textTransform: 'uppercase', letterSpacing: '2px' }}
                  />
                </div>
                <button
                  className="settings-change-password-button"
                  onClick={handleJoinGroup}
                  disabled={joiningGroup || !inviteCode.trim()}
                >
                  {joiningGroup ? 'Присоединение...' : 'Присоединиться'}
                </button>
              </div>
            </>
          )}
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
      </div>
    </div>
  );
}

export default Settings;
