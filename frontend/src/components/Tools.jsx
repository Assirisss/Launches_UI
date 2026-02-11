import React from 'react';
import { Routes, Route, Link, useLocation, Outlet } from 'react-router-dom';
import Transcriber from './Transcriber';
import GrammarChecker from './GrammarChecker';
import Extract from './Extract';
import PresentationList from './PresentationList';
import PresentationBuilder from './PresentationBuilder';
import './Tools.css';

function Tools() {
  const location = useLocation();

  // Hide header/nav when inside the presentation editor
  const isBuilderView = /\/tools\/presentations\/[^/]+/.test(location.pathname);

  return (
    <div className={`tools-container ${isBuilderView ? 'tools-container-builder' : ''}`}>
      {!isBuilderView && (
        <div className="tools-header">
          <h2>Инструменты</h2>
          <nav className="tools-nav">
            <Link
              to="/tools/transcribe"
              className={location.pathname === '/tools/transcribe' || location.pathname === '/tools' ? 'active' : ''}
            >
              Транскрибация
            </Link>
            <Link
              to="/tools/grammar"
              className={location.pathname === '/tools/grammar' ? 'active' : ''}
            >
              Проверка грамматики
            </Link>
            <Link
              to="/tools/extract"
              className={location.pathname === '/tools/extract' ? 'active' : ''}
            >
              Выжимка
            </Link>
            <Link
              to="/tools/presentations"
              className={location.pathname.startsWith('/tools/presentations') ? 'active' : ''}
            >
              Презентации
            </Link>
          </nav>
        </div>
      )}
      <div className="tools-content">
        <Routes>
          <Route path="transcribe" element={<Transcriber />} />
          <Route path="grammar" element={<GrammarChecker />} />
          <Route path="extract" element={<Extract />} />
          <Route path="presentations" element={<PresentationList />} />
          <Route path="presentations/new" element={<PresentationBuilder />} />
          <Route path="presentations/:id" element={<PresentationBuilder />} />
          <Route index element={<Transcriber />} />
        </Routes>
      </div>
    </div>
  );
}

export default Tools;
