import React, { useState, useEffect } from 'react';
import { telegramAPI } from '../api/telegram';
import './TelegramAuth.css';

/**
 * TelegramAuth component for user authentication with Telegram
 */
function TelegramAuth() {
  const [authStatus, setAuthStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  // Form states
  const [step, setStep] = useState('phone'); // 'phone' | 'code' | 'authorized'
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [needs2FA, setNeeds2FA] = useState(false);
  const [processing, setProcessing] = useState(false);

  // Load auth status on mount
  useEffect(() => {
    checkAuthStatus();
  }, []);

  const checkAuthStatus = async () => {
    try {
      setLoading(true);
      setError(null);
      const status = await telegramAPI.getAuthStatus();
      setAuthStatus(status);
      if (status.authorized) {
        setStep('authorized');
      }
    } catch (err) {
      console.warn('Could not check Telegram auth status:', err);
      // Silently handle errors - assume not authorized and show the form
      // This can happen on first load, after logout, or if service is unavailable
      setAuthStatus({ authorized: false });
      // Only show error for network issues, not for expected cases
      if (!err.response) {
        // Network error
        setError('Не удалось подключиться к серверу. Проверьте соединение.');
      }
      // For 503 or other server errors, silently continue - user can try to auth
    } finally {
      setLoading(false);
    }
  };

  const handleSendCode = async (e) => {
    e.preventDefault();
    if (!phone.trim()) {
      setError('Введите номер телефона');
      return;
    }

    try {
      setProcessing(true);
      setError(null);
      setSuccess(null);

      const result = await telegramAPI.sendCode(phone);

      if (result.message === 'Already authorized') {
        setSuccess(`Вы уже авторизованы как ${result.first_name || result.username}`);
        setStep('authorized');
        await checkAuthStatus();
      } else {
        setSuccess('Код отправлен в Telegram. Проверьте сообщения.');
        setStep('code');
      }
    } catch (err) {
      console.error('Error sending code:', err);
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : 'Ошибка отправки кода');
    } finally {
      setProcessing(false);
    }
  };

  const handleVerifyCode = async (e) => {
    e.preventDefault();
    if (!code.trim()) {
      setError('Введите код подтверждения');
      return;
    }

    try {
      setProcessing(true);
      setError(null);
      setSuccess(null);

      const result = await telegramAPI.verifyCode(phone, code, password || null);

      setSuccess(`Успешная авторизация! Привет, ${result.first_name}!`);
      setStep('authorized');
      await checkAuthStatus();

      // Reset form
      setPhone('');
      setCode('');
      setPassword('');
      setNeeds2FA(false);
    } catch (err) {
      console.error('Error verifying code:', err);
      const rawDetail = err.response?.data?.detail;
      const errorMessage = typeof rawDetail === 'string' ? rawDetail : 'Ошибка проверки кода';

      // Check if 2FA is required
      if (errorMessage.includes('2FA password required')) {
        setNeeds2FA(true);
        setError('Требуется пароль двухфакторной аутентификации');
      } else {
        setError(errorMessage);
      }
    } finally {
      setProcessing(false);
    }
  };

  const handleLogout = async () => {
    try {
      setProcessing(true);
      setError(null);
      setSuccess(null);

      await telegramAPI.logout();

      setSuccess('Вы вышли из Telegram');
      setStep('phone');
      setAuthStatus(null);

      // Reset form
      setPhone('');
      setCode('');
      setPassword('');
      setNeeds2FA(false);
    } catch (err) {
      console.error('Error logging out:', err);
      setError(err.response?.data?.detail || 'Ошибка выхода');
    } finally {
      setProcessing(false);
    }
  };

  const handleBack = () => {
    setStep('phone');
    setCode('');
    setPassword('');
    setNeeds2FA(false);
    setError(null);
    setSuccess(null);
  };

  if (loading) {
    return (
      <div className="telegram-auth">
        <div className="telegram-auth-loading">
          <div className="spinner"></div>
          <p>Проверка статуса Telegram...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="telegram-auth">
      <div className="telegram-auth-header">
        <div className="telegram-auth-icon">
          <svg viewBox="0 0 24 24" fill="currentColor">
            <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm4.64 6.8c-.15 1.58-.8 5.42-1.13 7.19-.14.75-.42 1-.68 1.03-.58.05-1.02-.38-1.58-.75-.88-.58-1.38-.94-2.23-1.5-.99-.65-.35-1.01.22-1.59.15-.15 2.71-2.48 2.76-2.69a.2.2 0 00-.05-.18c-.06-.05-.14-.03-.21-.02-.09.02-1.49.95-4.22 2.79-.4.27-.76.41-1.08.4-.36-.01-1.04-.2-1.55-.37-.63-.2-1.12-.31-1.08-.66.02-.18.27-.36.74-.55 2.92-1.27 4.86-2.11 5.83-2.51 2.78-1.16 3.35-1.36 3.73-1.36.08 0 .27.02.39.12.1.08.13.19.14.27-.01.06.01.24 0 .38z"/>
          </svg>
        </div>
        <h3>Авторизация Telegram</h3>
        <p className="telegram-auth-description">
          Для парсинга постов из Telegram каналов необходимо авторизоваться в Telegram
        </p>
      </div>

      {error && (
        <div className="telegram-auth-alert telegram-auth-alert-error">
          {error}
        </div>
      )}

      {success && (
        <div className="telegram-auth-alert telegram-auth-alert-success">
          {success}
        </div>
      )}

      {step === 'authorized' && authStatus?.authorized && (
        <div className="telegram-auth-status">
          <div className="telegram-auth-user">
            <div className="telegram-auth-user-icon">✅</div>
            <div className="telegram-auth-user-info">
              <div className="telegram-auth-user-name">
                {authStatus.first_name} {authStatus.last_name || ''}
              </div>
              {authStatus.username && (
                <div className="telegram-auth-user-username">
                  @{authStatus.username}
                </div>
              )}
            </div>
          </div>
          <button
            className="telegram-auth-logout-button"
            onClick={handleLogout}
            disabled={processing}
          >
            {processing ? 'Выход...' : 'Выйти из Telegram'}
          </button>
        </div>
      )}

      {step === 'phone' && (
        <form onSubmit={handleSendCode} className="telegram-auth-form">
          <div className="telegram-auth-field">
            <label htmlFor="telegram-phone">
              Номер телефона
            </label>
            <p className="telegram-auth-field-hint">
              Введите номер в международном формате (например: +79991234567)
            </p>
            <input
              id="telegram-phone"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+79991234567"
              className="telegram-auth-input"
              disabled={processing}
              required
            />
          </div>
          <button
            type="submit"
            className="telegram-auth-button"
            disabled={processing || !phone.trim()}
          >
            {processing ? 'Отправка...' : 'Отправить код'}
          </button>
        </form>
      )}

      {step === 'code' && (
        <form onSubmit={handleVerifyCode} className="telegram-auth-form">
          <div className="telegram-auth-field">
            <label htmlFor="telegram-code">
              Код подтверждения
            </label>
            <p className="telegram-auth-field-hint">
              Введите код, который пришел в Telegram на номер {phone}
            </p>
            <input
              id="telegram-code"
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="12345"
              className="telegram-auth-input"
              disabled={processing}
              required
            />
          </div>

          {needs2FA && (
            <div className="telegram-auth-field">
              <label htmlFor="telegram-password">
                Пароль 2FA
              </label>
              <p className="telegram-auth-field-hint">
                Требуется пароль двухфакторной аутентификации
              </p>
              <input
                id="telegram-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Введите пароль 2FA"
                className="telegram-auth-input"
                disabled={processing}
              />
            </div>
          )}

          <div className="telegram-auth-buttons">
            <button
              type="button"
              className="telegram-auth-button telegram-auth-button-secondary"
              onClick={handleBack}
              disabled={processing}
            >
              Назад
            </button>
            <button
              type="submit"
              className="telegram-auth-button"
              disabled={processing || !code.trim()}
            >
              {processing ? 'Проверка...' : 'Подтвердить'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

export default TelegramAuth;
