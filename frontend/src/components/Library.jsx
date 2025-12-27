import React from 'react';
import { Routes, Route, Link, useLocation } from 'react-router-dom';
import BookUploader from './BookUploader';
import OfferBookUploader from './OfferBookUploader';
import ObjectionBookUploader from './ObjectionBookUploader';
import './Library.css';

function Library() {
  const location = useLocation();
  
  return (
    <div className="library-container">
      <div className="library-header">
        <h2>📚 Библиотека</h2>
        <nav className="library-nav">
          <Link
            to="/library/posts"
            className={location.pathname === '/library/posts' ? 'active' : ''}
          >
            📚 Библиотека для написания постов
          </Link>
          <Link
            to="/library/offers"
            className={location.pathname === '/library/offers' ? 'active' : ''}
          >
            📚 Библиотека книг по офферам
          </Link>
          <Link
            to="/library/objections"
            className={location.pathname === '/library/objections' ? 'active' : ''}
          >
            📚 Библиотека книг по возражениям
          </Link>
        </nav>
      </div>
      <div className="library-content">
        <Routes>
          <Route path="posts" element={<BookUploader />} />
          <Route path="offers" element={<OfferBookUploader />} />
          <Route path="objections" element={<ObjectionBookUploader />} />
          <Route index element={
            <div className="library-welcome">
              <h3>Добро пожаловать в Библиотеку</h3>
              <p>Выберите раздел из меню выше</p>
            </div>
          } />
        </Routes>
      </div>
    </div>
  );
}

export default Library;

