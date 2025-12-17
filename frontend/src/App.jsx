import React, { useEffect } from 'react'
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom'
import BookUploader from './components/BookUploader'
import LightRAGWebUI from './components/LightRAGWebUI'
import KnowledgeGraph from './components/KnowledgeGraph'
import PostWriter from './components/PostWriter'
import Tools from './components/Tools'
import ExpertSelection from './components/ExpertSelection'
import ExpertWork from './components/ExpertWork'
import './App.css'

function Navigation() {
  const location = useLocation()
  
  // Логирование только в dev режиме
  useEffect(() => {
    if (import.meta.env.DEV) {
      console.log('Navigation: current pathname =', location.pathname);
    }
  }, [location.pathname]);
  
  return (
    <nav className="main-nav">
      <Link 
        to="/expert-selection" 
        className={location.pathname === '/expert-selection' ? 'active' : ''}
      >
        👤 Подбор Эксперта
      </Link>
      <Link 
        to="/expert-work" 
        className={location.pathname.startsWith('/expert-work') ? 'active' : ''}
      >
        💼 Работа с экспертом
      </Link>
      <Link 
        to="/tools" 
        className={location.pathname.startsWith('/tools') ? 'active' : ''}
      >
        🛠️ Инструменты
      </Link>
    </nav>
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
        <div className="App">
          <header className="App-header">
            <h1>📚 Launches UI</h1>
            <p>Управление знаниями и документами</p>
            <Navigation />
          </header>
          <main>
            <Routes>
              <Route path="/expert-selection" element={<ExpertSelection />} />
              <Route path="/expert-work/*" element={<ExpertWork />} />
              <Route path="/tools/*" element={<Tools />} />
              <Route path="/" element={<ExpertSelection />} />
              {/* Старые маршруты для обратной совместимости */}
              <Route path="/lightrag" element={<LightRAGWebUI />} />
              <Route path="/graph" element={<KnowledgeGraph />} />
              <Route path="/post" element={<PostWriter />} />
            </Routes>
          </main>
        </div>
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
