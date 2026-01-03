import React, { useEffect } from 'react'
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom'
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
import LoginPage from './components/LoginPage'
import RegisterPage from './components/RegisterPage'
import ProtectedRoute from './components/ProtectedRoute'
import ApiKeyWarning from './components/ApiKeyWarning'
import { setupAxiosInterceptors } from './api/axiosSetup'
import { authAPI } from './api/auth'
import './App.css'

// Setup axios interceptors on app load
setupAxiosInterceptors();

function Sidebar() {
  const location = useLocation()
  const user = authAPI.getUser()

  const handleLogout = () => {
    authAPI.logout();
    window.location.href = '/login';
  }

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
          to="/offers"
          className={`nav-item ${location.pathname.startsWith('/offers') ? 'active' : ''}`}
        >
          <span className="nav-icon">💼</span>
          <span className="nav-text">Оффера</span>
        </Link>
        <Link
          to="/library"
          className={`nav-item ${location.pathname.startsWith('/library') ? 'active' : ''}`}
        >
          <span className="nav-icon">📚</span>
          <span className="nav-text">Библиотека</span>
        </Link>
        <Link
          to="/materials"
          className={`nav-item ${location.pathname.startsWith('/materials') ? 'active' : ''}`}
        >
          <span className="nav-icon">📎</span>
          <span className="nav-text">Материалы</span>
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
          to="/settings"
          className={`nav-item ${location.pathname === '/settings' ? 'active' : ''}`}
        >
          <span className="nav-icon">⚙️</span>
          <span className="nav-text">Настройки</span>
        </Link>
      </nav>

      <div className="sidebar-footer">
        <div className="user-info">
          <span className="user-name">{user?.username || 'Пользователь'}</span>
          <span className="user-role">{user?.role || 'user'}</span>
        </div>
        <button className="logout-button" onClick={handleLogout}>
          Выйти
        </button>
      </div>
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

          {/* Protected routes */}
          <Route path="/*" element={
            <ProtectedRoute>
              <div className="App">
                <ApiKeyWarning />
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
                    <Route path="/" element={<ExpertSelection />} />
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
