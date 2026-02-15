import React, { useEffect } from 'react'
import { BrowserRouter as Router, Routes, Route, Link, Navigate, useLocation } from 'react-router-dom'
import BookUploader from './components/BookUploader'
import LightRAGWebUI from './components/LightRAGWebUI'
import KnowledgeGraph from './components/KnowledgeGraph'
import PostWriter from './components/PostWriter'
import Tools from './components/Tools'
import ExpertSelection from './components/ExpertSelection'
import ExpertWork from './components/ExpertWork'
import ExpertDetail from './components/ExpertDetail'
import OfferCollection from './components/OfferCollection'
import Library from './components/Library'
import ObjectionHandler from './components/ObjectionHandler'
import Settings from './components/Settings'
import Materials from './components/Materials'
import AdminPanel from './components/AdminPanel'
import TelegramBot from './components/TelegramBot'
import AutoSearch from './components/AutoSearch'
import TrendSearch from './components/TrendSearch'
import LoginPage from './components/LoginPage'
import RegisterPage from './components/RegisterPage'
import EmailVerificationPage from './components/EmailVerificationPage'
import ForgotPasswordPage from './components/ForgotPasswordPage'
import PasswordResetVerificationPage from './components/PasswordResetVerificationPage'
import ProtectedRoute from './components/ProtectedRoute'
import LandingPage from './components/landing/LandingPage'
import { setupAxiosInterceptors } from './api/axiosSetup'
import { authAPI } from './api/auth'
import './App.css'

// Setup axios interceptors on app load
setupAxiosInterceptors();

function Sidebar() {
  const location = useLocation()
  const user = authAPI.getUser()

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div className="logo">
          <div className="logo-icon"></div>
          <span className="logo-text">Launches UI</span>
        </div>
      </div>

      <nav className="sidebar-nav">
        <Link
          to="/expert-selection"
          className={`nav-item ${location.pathname === '/expert-selection' || location.pathname === '/' || location.pathname.startsWith('/expert-selection/') ? 'active' : ''}`}
        >
          <span className="nav-icon">👤</span>
          <span className="nav-text">Подбор Эксперта</span>
        </Link>
        <Link
          to="/expert-work"
          className={`nav-item ${location.pathname.startsWith('/expert-work') ? 'active' : ''}`}
        >
          <span className="nav-icon">💼</span>
          <span className="nav-text">Работа с экспертом</span>
        </Link>
        <Link
          to="/objections"
          className={`nav-item ${location.pathname.startsWith('/objections') ? 'active' : ''}`}
        >
          <span className="nav-icon">💬</span>
          <span className="nav-text">Отработка возражений</span>
        </Link>
        <Link
          to="/tools"
          className={`nav-item ${location.pathname.startsWith('/tools') ? 'active' : ''}`}
        >
          <span className="nav-icon">🛠️</span>
          <span className="nav-text">Инструменты</span>
        </Link>
        <Link
          to="/materials"
          className={`nav-item ${location.pathname.startsWith('/materials') ? 'active' : ''}`}
        >
          <span className="nav-icon">📎</span>
          <span className="nav-text">Материалы</span>
        </Link>
        <Link
          to="/settings"
          className={`nav-item ${location.pathname === '/settings' ? 'active' : ''}`}
        >
          <span className="nav-icon">⚙️</span>
          <span className="nav-text">Настройки</span>
        </Link>
        {(user?.role === 'admin' || user?.role === 'pro' || user?.role === 'super_admin') && (
          <>
            <Link
              to="/auto-search"
              className={`nav-item ${location.pathname === '/auto-search' ? 'active' : ''}`}
            >
              <span className="nav-icon">🔍</span>
              <span className="nav-text">Авто-Поиск</span>
            </Link>
            <Link
              to="/telegram-bot"
              className={`nav-item ${location.pathname === '/telegram-bot' ? 'active' : ''}`}
            >
              <span className="nav-icon">🤖</span>
              <span className="nav-text">Telegram Бот</span>
            </Link>
          </>
        )}
        {(user?.role === 'admin' || user?.role === 'super_admin') && (
          <>
            <Link
              to="/trends"
              className={`nav-item ${location.pathname === '/trends' ? 'active' : ''}`}
            >
              <span className="nav-icon">📊</span>
              <span className="nav-text">Поиск трендов</span>
            </Link>
            <Link
              to="/admin"
              className={`nav-item ${location.pathname === '/admin' ? 'active' : ''}`}
            >
              <span className="nav-icon">👑</span>
              <span className="nav-text">Admin Panel</span>
            </Link>
          </>
        )}
      </nav>

      {user && (
        <div className="sidebar-user-info">
          <div className={`user-info-avatar user-avatar-${user.role.replace('_', '-')}`}>
            {user.role === 'super_admin' && '👑'}
            {user.role === 'admin' && '⭐'}
            {user.role === 'pro' && '💎'}
            {user.role === 'user' && '👤'}
          </div>
          <div className="user-info-details">
            <div className="user-info-name">{user.username}</div>
            <div className="user-info-role">
              {user.role === 'super_admin' ? 'Супер админ' :
               user.role === 'admin' ? 'Администратор' :
               user.role === 'pro' ? 'Pro пользователь' : 'Пользователь'}
            </div>
            {user.group_id && (
              <div className="user-info-group" style={{ fontSize: '11px', color: 'var(--text-muted, #888)', marginTop: '2px' }}>
                👥 Группа
              </div>
            )}
          </div>
        </div>
      )}
    </aside>
  )
}

function App() {
  // Логирование только в dev режиме
  if (import.meta.env.DEV) {
    console.log('App component rendered');
  }
  
  try {
    return (
      <Router>
        <Routes>
          {/* Public routes */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/verify-email" element={<EmailVerificationPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password-verify" element={<PasswordResetVerificationPage />} />

          {/* Landing page — public */}
          <Route path="/" element={
            authAPI.isAuthenticated()
              ? <Navigate to="/expert-selection" replace />
              : <LandingPage />
          } />

          {/* Protected routes */}
          <Route path="/*" element={
            <ProtectedRoute>
              <div className="App">
                <Sidebar />
                <div className="main-content">
                  <Routes>
                    <Route path="/expert-selection" element={<ExpertSelection />} />
                    <Route path="/expert-selection/:expertId" element={<ExpertDetail />} />
                    <Route path="/library/*" element={<Library />} />
                    <Route path="/expert-work/*" element={<ExpertWork />} />
                    <Route path="/objections" element={<ObjectionHandler />} />
                    <Route path="/tools/*" element={<Tools />} />
                    <Route path="/offers" element={<OfferCollection />} />
                    <Route path="/materials" element={<Materials />} />
                    <Route path="/settings" element={<Settings />} />
                    <Route path="/admin" element={<AdminPanel />} />
                    <Route path="/telegram-bot" element={<TelegramBot />} />
                    <Route path="/auto-search" element={<AutoSearch />} />
                    <Route path="/trends" element={<TrendSearch />} />
                    {/* Старые маршруты для обратной совместимости */}
                    <Route path="/lightrag" element={<LightRAGWebUI />} />
                    <Route path="/graph" element={<KnowledgeGraph />} />
                    <Route path="/post" element={<PostWriter />} />
                  </Routes>
                </div>
              </div>
            </ProtectedRoute>
          } />
        </Routes>
      </Router>
    )
  } catch (error) {
    console.error('App render error:', error);
    return (
      <div className="App">
        <div style={{ padding: '20px', color: 'red' }}>
          <h1>Ошибка загрузки приложения</h1>
          <p>{error.message}</p>
          <pre>{error.stack}</pre>
        </div>
      </div>
    );
  }
}

export default App
