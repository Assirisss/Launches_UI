import React from 'react';
import { Routes, Route, Link, useLocation, Outlet } from 'react-router-dom';
import Transcriber from './Transcriber';
import GrammarChecker from './GrammarChecker';
import Extract from './Extract';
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
            🎤 Транскрибация
          </Link>
          <Link
            to="/tools/grammar"
            className={location.pathname === '/tools/grammar' ? 'active' : ''}
          >
            📝 Проверка грамматики
          </Link>
          <Link
            to="/tools/extract"
            className={location.pathname === '/tools/extract' ? 'active' : ''}
          >
            📝 Выжимка
          </Link>
        </nav>
      </div>
      <div className="tools-content">
        <Routes>
          <Route path="transcribe" element={<Transcriber />} />
          <Route path="grammar" element={<GrammarChecker />} />
          <Route path="extract" element={<Extract />} />
          <Route index element={<Transcriber />} />
        </Routes>
      </div>
    </div>
  );
}

export default Tools;




