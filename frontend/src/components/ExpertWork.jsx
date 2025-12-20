import React from 'react';
import { Routes, Route, Link, useLocation } from 'react-router-dom';
import BookUploader from './BookUploader';
import KnowledgeGraph from './KnowledgeGraph';
import PostWriter from './PostWriter';
import ContentPlan from './ContentPlan';
import './ExpertWork.css';

function ExpertWork() {
  const location = useLocation();
  
  return (
    <div className="expert-work-container">
      <div className="expert-work-header">
        <h2>💼 Работа с экспертом</h2>
        <nav className="expert-work-nav">
          <Link 
            to="/expert-work/library" 
            className={location.pathname === '/expert-work/library' ? 'active' : ''}
          >
            📚 Библиотека для написания постов
          </Link>
          <Link 
            to="/expert-work/graph" 
            className={location.pathname === '/expert-work/graph' ? 'active' : ''}
          >
            🕸️ Граф знаний
          </Link>
          <Link 
            to="/expert-work/post" 
            className={location.pathname === '/expert-work/post' ? 'active' : ''}
          >
            ✍️ Написание текста для поста
          </Link>
          <Link 
            to="/expert-work/content-plan" 
            className={location.pathname === '/expert-work/content-plan' ? 'active' : ''}
          >
            📅 Контент план
          </Link>
        </nav>
      </div>
      <div className="expert-work-content">
        <Routes>
          <Route path="library" element={<BookUploader />} />
          <Route path="post" element={<PostWriter />} />
          <Route path="graph" element={<KnowledgeGraph />} />
          <Route path="content-plan" element={<ContentPlan />} />
          <Route index element={
            <div className="expert-work-welcome">
              <h3>Добро пожаловать в Работу с экспертом</h3>
              <p>Выберите раздел из меню выше</p>
            </div>
          } />
        </Routes>
      </div>
    </div>
  );
}

export default ExpertWork;



