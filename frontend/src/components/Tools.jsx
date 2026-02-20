import React from 'react';
import { Routes, Route, Link, useLocation, Outlet } from 'react-router-dom';
import GrammarChecker from './GrammarChecker';
import VideoUnpack from './VideoUnpack';
import './Tools.css';

function Tools() {
  const location = useLocation();

  return (
    <div className="tools-container">
      <div className="tools-header">
        <h2>Инструменты</h2>
        <nav className="tools-nav">
          <Link
            to="/tools/unpack"
            className={location.pathname === '/tools/unpack' || location.pathname === '/tools' ? 'active' : ''}
          >
            Распаковка видео
          </Link>
          <Link
            to="/tools/grammar"
            className={location.pathname === '/tools/grammar' ? 'active' : ''}
          >
            Проверка грамматики
          </Link>
        </nav>
      </div>
      <div className="tools-content">
        <Routes>
          <Route path="unpack" element={<VideoUnpack />} />
          <Route path="grammar" element={<GrammarChecker />} />
          <Route index element={<VideoUnpack />} />
        </Routes>
      </div>
    </div>
  );
}

export default Tools;
