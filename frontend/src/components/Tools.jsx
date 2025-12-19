import React from 'react';
import { Routes, Route, Link, useLocation, Outlet } from 'react-router-dom';
import AudioTranscriber from './AudioTranscriber';
import GrammarChecker from './GrammarChecker';
import './Tools.css';

function Tools() {
  const location = useLocation();
  
  return (
    <div className="tools-container">
      <div className="tools-header">
        <h2>🛠️ Инструменты</h2>
        <nav className="tools-nav">
          <Link 
            to="/tools/transcribe" 
            className={location.pathname === '/tools/transcribe' || location.pathname === '/tools' ? 'active' : ''}
          >
            🎙️ Транскрибация
          </Link>
          <Link 
            to="/tools/grammar" 
            className={location.pathname === '/tools/grammar' ? 'active' : ''}
          >
            📝 Проверка грамматики
          </Link>
        </nav>
      </div>
      <div className="tools-content">
        <Routes>
          <Route path="transcribe" element={<AudioTranscriber />} />
          <Route path="grammar" element={<GrammarChecker />} />
          <Route index element={
            <div className="tools-welcome">
              <h3>Добро пожаловать в Инструменты</h3>
              <p>Выберите инструмент из меню выше</p>
            </div>
          } />
        </Routes>
      </div>
    </div>
  );
}

export default Tools;

