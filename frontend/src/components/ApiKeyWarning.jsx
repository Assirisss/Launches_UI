import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { getSetting } from '../api/settings';
import './ApiKeyWarning.css';

function ApiKeyWarning() {
  const [hasApiKey, setHasApiKey] = useState(true);
  const [isDismissed, setIsDismissed] = useState(false);
  const [loading, setLoading] = useState(true);
  const location = useLocation();

  // Check if previously dismissed in this session - do this first
  useEffect(() => {
    const dismissed = sessionStorage.getItem('apiKeyWarningDismissed');
    if (dismissed === 'true') {
      setIsDismissed(true);
    }
    // Check API key after checking dismissal status
    checkApiKey();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Re-check API key when navigating away from settings page (in case user just saved it)
  useEffect(() => {
    if (location.pathname !== '/settings') {
      // Small delay to allow settings to be saved
      const timer = setTimeout(() => {
        checkApiKey();
      }, 500);
      return () => clearTimeout(timer);
    }
  }, [location.pathname]);

  const checkApiKey = async () => {
    try {
      setLoading(true);
      // getSetting returns null (not throws) if setting not found (404)
      const settings = await getSetting('polza_api_key');
      
      // Check if settings exist and have valid API key
      const hasKey = !!(settings && 
                        settings.api_key && 
                        typeof settings.api_key === 'string' && 
                        settings.api_key.trim().length > 0);
      
      setHasApiKey(hasKey);
      
      // If API key exists, reset dismissed state (user has configured it)
      if (hasKey) {
        setIsDismissed(false);
        sessionStorage.removeItem('apiKeyWarningDismissed');
      }
      // If API key doesn't exist, always show banner (reset dismissed state)
      // This ensures users without API key always see the warning
      if (!hasKey) {
        setIsDismissed(false);
        sessionStorage.removeItem('apiKeyWarningDismissed');
      }
      
      console.log('[ApiKeyWarning] API key check:', {
        hasSettings: !!settings,
        hasApiKey: hasKey,
        apiKeyLength: settings?.api_key?.length || 0,
        isDismissed,
        location: location.pathname,
        shouldShow: !hasKey && !isDismissed && location.pathname !== '/settings'
      });
    } catch (e) {
      console.error('[ApiKeyWarning] Error checking API key:', e);
      // On any error, assume no key to be safe and show warning
      setHasApiKey(false);
    } finally {
      setLoading(false);
    }
  };

  const handleDismiss = () => {
    setIsDismissed(true);
    // Store dismissal in sessionStorage (will reset on page reload)
    sessionStorage.setItem('apiKeyWarningDismissed', 'true');
  };

  // Don't show warning if:
  // - Still loading
  // - Has API key
  // - User dismissed it
  // - User is on settings page (they're already configuring it)
  const shouldHide = loading || hasApiKey || isDismissed || location.pathname === '/settings';
  
  console.log('[ApiKeyWarning] Render check:', {
    loading,
    hasApiKey,
    isDismissed,
    pathname: location.pathname,
    shouldHide,
    willShow: !shouldHide
  });

  // TEMPORARY: Uncomment to test if banner CSS works
  // if (false) { // Force show for testing

  if (shouldHide) {
    return null;
  }

  console.log('[ApiKeyWarning] Rendering banner - banner should be visible now!');

  return (
    <div className="api-key-warning">
      <div className="api-key-warning-content">
        <div className="api-key-warning-icon">⚠️</div>
        <div className="api-key-warning-text">
          <strong>API ключ не настроен</strong>
          <p>
            Для работы сервиса необходимо добавить API ключ от Polza.ai в настройках.
            Без API ключа функции генерации постов, анализа экспертов и транскрипции не будут работать.
          </p>
        </div>
        <div className="api-key-warning-actions">
          <Link to="/settings" className="api-key-warning-button-primary">
            Перейти в настройки
          </Link>
          <button onClick={handleDismiss} className="api-key-warning-button-secondary">
            Закрыть
          </button>
        </div>
      </div>
    </div>
  );
}

export default ApiKeyWarning;

