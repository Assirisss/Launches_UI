import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { authAPI } from '../api/auth';
import './AuthPages.css';

function PasswordResetVerificationPage() {
  const [code, setCode] = useState(['', '', '', '', '', '']);
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [loading, setLoading] = useState(false);
  const [resendLoading, setResendLoading] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [codeVerified, setCodeVerified] = useState(false);

  const navigate = useNavigate();
  const location = useLocation();
  const inputRefs = useRef([]);

  const userId = location.state?.userId;
  const email = location.state?.email;

  useEffect(() => {
    if (!userId) {
      navigate('/forgot-password');
      return;
    }

    if (inputRefs.current[0]) {
      inputRefs.current[0].focus();
    }
  }, [userId, navigate]);

  useEffect(() => {
    if (resendCooldown <= 0) return;

    const timer = setInterval(() => {
      setResendCooldown(prev => {
        if (prev <= 1) {
          clearInterval(timer);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [resendCooldown]);

  const handleInputChange = (index, value) => {
    if (value && !/^\d$/.test(value)) return;

    const newCode = [...code];
    newCode[index] = value;
    setCode(newCode);

    if (value && index < 5) {
      inputRefs.current[index + 1]?.focus();
    }

    // Auto-verify when all 6 digits entered
    if (value && index === 5 && newCode.every(digit => digit)) {
      handleVerifyCode(newCode.join(''));
    }
  };

  const handleKeyDown = (index, e) => {
    if (e.key === 'Backspace' && !code[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    }
  };

  const handlePaste = (e) => {
    e.preventDefault();
    const pastedData = e.clipboardData.getData('text').trim();
    const digits = pastedData.replace(/\D/g, '');

    if (digits.length > 0) {
      const digitsToUse = digits.substring(0, 6);
      const newCode = [...code];

      for (let i = 0; i < digitsToUse.length; i++) {
        newCode[i] = digitsToUse[i];
      }

      setCode(newCode);

      if (digitsToUse.length === 6) {
        inputRefs.current[5]?.focus();
        setTimeout(() => {
          handleVerifyCode(digitsToUse);
        }, 150);
      } else {
        const nextIndex = Math.min(digitsToUse.length, 5);
        inputRefs.current[nextIndex]?.focus();
      }
    }
  };

  const handleVerifyCode = async (codeString) => {
    const verificationCode = codeString || code.join('');

    if (verificationCode.length !== 6) {
      setError('Введите 6-значный код');
      return;
    }

    setError('');
    setLoading(true);

    try {
      await authAPI.verifyResetCode(userId, verificationCode);
      setCodeVerified(true);
      setSuccess('Код подтвержден! Введите новый пароль');
      setLoading(false);
    } catch (err) {
      console.error('Verification error:', err);
      setError(err.response?.data?.detail || 'Неверный код. Попробуйте снова.');
      setCode(['', '', '', '', '', '']);
      inputRefs.current[0]?.focus();
      setLoading(false);
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    setError('');

    if (newPassword.length < 6) {
      setError('Пароль должен быть не менее 6 символов');
      return;
    }

    if (newPassword !== confirmPassword) {
      setError('Пароли не совпадают');
      return;
    }

    setLoading(true);

    try {
      await authAPI.resetPassword(userId, code.join(''), newPassword);
      setSuccess('Пароль успешно изменен! Перенаправление...');

      setTimeout(() => {
        navigate('/login');
      }, 2000);
    } catch (err) {
      console.error('Reset password error:', err);
      setError(err.response?.data?.detail || 'Ошибка при сбросе пароля');
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    setError('');
    setResendLoading(true);

    try {
      await authAPI.resendResetCode(userId);
      setSuccess('Код отправлен повторно!');
      setResendCooldown(60);
      setTimeout(() => setSuccess(''), 3000);
    } catch (err) {
      console.error('Resend error:', err);
      setError(err.response?.data?.detail || 'Не удалось отправить код');
    } finally {
      setResendLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-container">
        <div className="auth-header">
          <h1>{codeVerified ? 'Новый пароль' : 'Введите код'}</h1>
          <p>
            {codeVerified
              ? 'Придумайте новый надежный пароль'
              : <>Код отправлен на<br/><strong>{email}</strong></>
            }
          </p>
        </div>

        {!codeVerified ? (
          <div className="auth-form">
            {error && (
              <div className="error-message">
                {error}
              </div>
            )}

            {success && (
              <div className="success-message">
                {success}
              </div>
            )}

            <div className="verification-code-container">
              {code.map((digit, index) => (
                <input
                  key={index}
                  ref={el => inputRefs.current[index] = el}
                  type="text"
                  inputMode="numeric"
                  maxLength="1"
                  value={digit}
                  onChange={(e) => handleInputChange(index, e.target.value)}
                  onKeyDown={(e) => handleKeyDown(index, e)}
                  onPaste={handlePaste}
                  disabled={loading}
                  className="code-input"
                  autoComplete="off"
                />
              ))}
            </div>

            <button
              type="button"
              onClick={() => handleVerifyCode()}
              className="auth-button"
              disabled={loading || code.some(d => !d)}
              style={{marginTop: '20px'}}
            >
              {loading ? 'Проверка...' : 'Подтвердить код'}
            </button>

            <div className="resend-container">
              <button
                type="button"
                onClick={handleResend}
                disabled={resendLoading || resendCooldown > 0}
                className="resend-button"
              >
                {resendLoading ? 'Отправка...' :
                 resendCooldown > 0 ? `Отправить код повторно (${resendCooldown}с)` :
                 'Отправить код повторно'}
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleResetPassword} className="auth-form">
            {error && (
              <div className="error-message">
                {error}
              </div>
            )}

            {success && (
              <div className="success-message">
                {success}
              </div>
            )}

            <div className="form-group">
              <label htmlFor="newPassword">Новый пароль</label>
              <input
                type="password"
                id="newPassword"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                disabled={loading}
                minLength={6}
                autoFocus
                autoComplete="new-password"
              />
            </div>

            <div className="form-group">
              <label htmlFor="confirmPassword">Подтвердите пароль</label>
              <input
                type="password"
                id="confirmPassword"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                disabled={loading}
                minLength={6}
                autoComplete="new-password"
              />
            </div>

            <button type="submit" className="auth-button" disabled={loading}>
              {loading ? 'Сохранение...' : 'Сохранить пароль'}
            </button>
          </form>
        )}

        <div className="auth-footer" style={{marginTop: '20px'}}>
          <p>
            <a href="/login" onClick={(e) => { e.preventDefault(); navigate('/login'); }}>
              Вернуться на страницу входа
            </a>
          </p>
        </div>
      </div>
    </div>
  );
}

export default PasswordResetVerificationPage;
