import React, { useEffect } from 'react'
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom'
import BookUploader from './components/BookUploader'
import LightRAGWebUI from './components/LightRAGWebUI'
import KnowledgeGraph from './components/KnowledgeGraph'
import PostWriter from './components/PostWriter'
import AudioTranscriber from './components/AudioTranscriber'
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
        to="/" 
        className={location.pathname === '/' ? 'active' : ''}
      >
        📚 Библиотека
      </Link>
      <Link 
        to="/lightrag" 
        className={location.pathname === '/lightrag' ? 'active' : ''}
      >
        📄 Документы
      </Link>
      <Link 
        to="/graph" 
        className={location.pathname === '/graph' ? 'active' : ''}
      >
        🕸️ Граф знаний
      </Link>
      <Link 
        to="/post" 
        className={location.pathname === '/post' ? 'active' : ''}
      >
        ✍️ Написание поста
      </Link>
      <Link 
        to="/transcribe" 
        className={location.pathname === '/transcribe' ? 'active' : ''}
      >
        🎙️ Транскрибация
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
              <Route path="/" element={<BookUploader />} />
              <Route path="/lightrag" element={<LightRAGWebUI />} />
              <Route path="/graph" element={<KnowledgeGraph />} />
              <Route path="/post" element={<PostWriter />} />
              <Route path="/transcribe" element={<AudioTranscriber />} />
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
