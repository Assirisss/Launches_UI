import React from 'react'
import { Routes, Route, Link, useLocation } from 'react-router-dom'
import ExpertSelection from './ExpertSelection'
import AutoSearch from './AutoSearch'
import ObjectionHandler from './ObjectionHandler'
import { authAPI } from '../api/auth'
import './SearchAnalytics.css'

function SearchAnalytics() {
  const location = useLocation()
  const user = authAPI.getUser()

  const isExpertsActive =
    location.pathname === '/analytics' ||
    location.pathname === '/analytics/experts' ||
    location.pathname.startsWith('/analytics/experts')

  return (
    <div className="search-analytics-container">
      <div className="search-analytics-header">
        <h2>🔎 Поиск и Аналитика</h2>
        <nav className="search-analytics-nav">
          <Link
            to="/analytics/experts"
            className={isExpertsActive ? 'active' : ''}
          >
            👤 Подбор Эксперта
          </Link>
          {(user?.role === 'admin' || user?.role === 'pro' || user?.role === 'super_admin') && (
            <Link
              to="/analytics/auto-search"
              className={location.pathname === '/analytics/auto-search' ? 'active' : ''}
            >
              🔍 Авто-Поиск
            </Link>
          )}
          <Link
            to="/analytics/objections"
            className={location.pathname === '/analytics/objections' ? 'active' : ''}
          >
            💬 Отработка возражений
          </Link>
        </nav>
      </div>
      <div className="search-analytics-content">
        <Routes>
          <Route path="experts" element={<ExpertSelection />} />
          <Route path="auto-search" element={<AutoSearch />} />
          <Route path="objections" element={<ObjectionHandler />} />
          <Route index element={<ExpertSelection />} />
        </Routes>
      </div>
    </div>
  )
}

export default SearchAnalytics
