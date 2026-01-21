import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { authAPI } from '../api/auth';
import './AuthPages.css';

function EmailVerificationPage() {
  const [code, setCode] = useState(['', '', '', '', '', '']);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [loading, setLoading] = useState(false);
  const [resendLoading, setResendLoading] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [attemptsLeft, setAttemptsLeft] = useState(null);
  const [expiresAt, setExpiresAt] = useState(null);
  const [blockedUntil, setBlockedUntil] = useState(null);
  const [timeRemaining, setTimeRemaining] = useState('');
  
  const navigate = useNavigate();
  const location = useLocation();
  const inputRefs = useRef([]);

  // Get user_id and email from location state (passed from registration)
  const userId = location.state?.userId;
  const email = location.state?.email;

  useEffect(() => {
    // Redirect if no userId
    if (!userId) {
      navigate('/login');
      return;
    }

    // Load verification status
    loadVerificationStatus();

    // Auto-focus first input
    if (inputRefs.current[0]) {
      inputRefs.current[0].focus();
    }
  }, [userId, navigate]);

  // Timer for code expiration
  useEffect(() => {
    if (!expiresAt) return;

    const timer = setInterval(() => {
      const now = new Date();
      const expires = new Date(expiresAt);
      const diff = expires - now;

      if (diff <= 0) {
        setTimeRemaining('Код истёк');
        clearInterval(timer);
      } else {
        const minutes = Math.floor(diff / 60000);
        const seconds = Math.floor((diff % 60000) / 1000);
        setTimeRemaining(`${minutes}:${seconds.toString().padStart(2, '0')}`);
      }
    }, 1000);

    return () => clearInterval(timer);
  }, [expiresAt]);

  // Resend cooldown timer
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

  const loadVerificationStatus = async () => {
    try {
      const status = await authAPI.getVerificationStatus(userId);
      setAttemptsLeft(status.attempts_left);
      setExpiresAt(status.expires_at);
      setBlockedUntil(status.blocked_until);

      if (status.is_verified) {
        setSuccess('Email уже подтверждён!');
        setTimeout(() => navigate('/login'), 2000);
      }
    } catch (err) {
      console.error('Error loading verification status:', err);
    }
  };

  const handleInputChange = (index, value) => {
    // Only allow digits
    if (value && !/^\d$/.test(value)) return;

    const newCode = [...code];
    newCode[index] = value;
    setCode(newCode);

    // Auto-focus next input
    if (value && index < 5) {
      inputRefs.current[index + 1]?.focus();
    }

    // Auto-submit when all 6 digits entered
    if (value && index === 5 && newCode.every(digit => digit)) {
      handleSubmit(null, newCode.join(''));
    }
  };

  const handleKeyDown = (index, e) => {
    // Handle backspace
    if (e.key === 'Backspace' && !code[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    }
  };

  const handlePaste = (e) => {
    e.preventDefault();
    const pastedData = e.clipboardData.getData('text').trim();

    // Extract only digits from pasted data (удаляем все нецифровые символы)
    const digits = pastedData.replace(/\D/g, '');

    // Если есть хотя бы одна цифра
    if (digits.length > 0) {
      // Берем первые 6 цифр (или меньше если их меньше)
      const digitsToUse = digits.substring(0, 6);
      const newCode = [...code];

      // Заполняем поля
      for (let i = 0; i < digitsToUse.length; i++) {
        newCode[i] = digitsToUse[i];
      }

      setCode(newCode);

      // Если вставили все 6 цифр - автоматически отправляем
      if (digitsToUse.length === 6) {
        inputRefs.current[5]?.focus();
        setTimeout(() => {
          handleSubmit(null, digitsToUse);
        }, 150);
      } else {
        // Иначе фокусируемся на следующем пустом поле
        const nextIndex = Math.min(digitsToUse.length, 5);
        inputRefs.current[nextIndex]?.focus();
      }
    }
  };

  const handleSubmit = async (e, codeString = null) => {
    if (e) e.preventDefault();

    const verificationCode = codeString || code.join('');
    
    if (verificationCode.length !== 6) {
      setError('Введите 6-значный код');
      return;
    }

    setError('');
    setLoading(true);

    try {
      const data = await authAPI.verifyEmail(userId, verificationCode);

      // Save token and user
      localStorage.setItem('auth_token', data.access_token);
      localStorage.setItem('user', JSON.stringify(data.user));

      setSuccess('Email подтверждён! Перенаправление...');
      
      // Redirect to main page
      setTimeout(() => {
        navigate('/');
      }, 1500);
    } catch (err) {
      console.error('Verification error:', err);
      const errorDetail = err.response?.data?.detail;
      
      if (typeof errorDetail === 'string') {
        setError(errorDetail);
      } else {
        setError('Неверный код. Попробуйте снова.');
      }

      // Reload status to get updated attempts
      await loadVerificationStatus();
      
      // Clear code inputs
      setCode(['', '', '', '', '', '']);
      inputRefs.current[0]?.focus();
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    setError('');
    setResendLoading(true);

    try {
      await authAPI.resendVerificationCode(userId);
      setSuccess('Код отправлен повторно!');
      setResendCooldown(60); // 60 seconds cooldown
      
      // Reload status
      await loadVerificationStatus();
      
      setTimeout(() => setSuccess(''), 3000);
    } catch (err) {
      console.error('Resend error:', err);
      const errorMessage = err.response?.data?.detail || 'Не удалось отправить код';
      setError(errorMessage);
    } finally {
      setResendLoading(false);
    }
  };

  if (blockedUntil && new Date(blockedUntil) > new Date()) {
    const blockedTime = new Date(blockedUntil);
    const now = new Date();
    const minutes = Math.ceil((blockedTime - now) / 60000);

    return (
      <div className="auth-page">
        <div className="auth-container">
          <div className="auth-header">
            <h1>⏱️ Временная блокировка</h1>
            <p>Слишком много неудачных попыток</p>
          </div>
          <div className="error-message">
            Попробуйте снова через {minutes} минут(ы)
          </div>
          <button 
            onClick={() => navigate('/login')}
            className="auth-button"
          >
            Вернуться на главную
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-page">
      <div className="auth-container">
        <div className="auth-header">
          <h1>📧 Подтверждение Email</h1>
          <p>
            Мы отправили код на<br/>
            <strong>{email}</strong>
          </p>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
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

          {attemptsLeft !== null && (
            <div className={`verification-info ${attemptsLeft <= 2 ? 'warning' : ''}`}>
              Осталось попыток: <strong>{attemptsLeft}</strong>
            </div>
          )}

          {timeRemaining && expiresAt && (
            <div className="verification-info">
              Код действителен: <strong>{timeRemaining}</strong>
            </div>
          )}

          <button 
            type="submit" 
            className="auth-button"
            disabled={loading || code.some(d => !d)}
          >
            {loading ? 'Проверка...' : 'Подтвердить'}
          </button>

          <div style={{
            textAlign: 'center',
            marginTop: '20px'
          }}>
            <button
              type="button"
              onClick={handleResend}
              disabled={resendLoading || resendCooldown > 0}
              style={{
                background: 'none',
                border: 'none',
                color: resendCooldown > 0 ? '#999' : '#007bff',
                cursor: resendCooldown > 0 ? 'not-allowed' : 'pointer',
                textDecoration: 'underline',
                fontSize: '14px'
              }}
            >
              {resendLoading ? 'Отправка...' : 
               resendCooldown > 0 ? `Отправить код повторно (${resendCooldown}с)` : 
               'Отправить код повторно'}
            </button>
          </div>
        </form>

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

export default EmailVerificationPage;

