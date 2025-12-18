import React from 'react';
import { Routes, Route, Link, useLocation, Outlet } from 'react-router-dom';
import AudioTranscriber from './AudioTranscriber';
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
        </nav>
      </div>
      <div className="tools-content">
        <Routes>
          <Route path="transcribe" element={<AudioTranscriber />} />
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

