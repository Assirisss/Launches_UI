import React from 'react';
import { Routes, Route, Link, useLocation } from 'react-router-dom';
import PostWriter from './PostWriter';
import ContentPlan from './ContentPlan';
import KnowledgeGraph from './KnowledgeGraph';
import './ExpertWork.css';

function ExpertWork() {
  const location = useLocation();
  
  return (
    <div className="expert-work-container">
      <div className="expert-work-header">
        <h2>💼 Работа с экспертом</h2>
        <nav className="expert-work-nav">
          <Link 
            to="/expert-work/graph" 
            className={location.pathname === '/expert-work/graph' || location.pathname === '/expert-work' ? 'active' : ''}
          >
            🕸️ Граф знаний
          </Link>
          <Link 
            to="/expert-work/post" 
            className={location.pathname === '/expert-work/post' ? 'active' : ''}
          >
            ✍️ Написание поста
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
          <Route path="graph" element={<KnowledgeGraph />} />
          <Route path="post" element={<PostWriter />} />
          <Route path="content-plan" element={<ContentPlan />} />
          <Route index element={<KnowledgeGraph />} />
        </Routes>
      </div>
    </div>
  );
}

export default ExpertWork;




