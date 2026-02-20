import React from 'react'

export default function VideoPlaceholder({ title = 'Демо видео' }) {
  return (
    <div className="video-placeholder">
      <div className="video-placeholder__inner">
        <div className="video-placeholder__icon">
          <svg width="48" height="48" viewBox="0 0 48 48" fill="none">
            <circle cx="24" cy="24" r="23" stroke="rgba(0,122,255,0.4)" strokeWidth="2" />
            <path d="M20 16L34 24L20 32V16Z" fill="rgba(0,122,255,0.6)" />
          </svg>
        </div>
        <span className="video-placeholder__title">{title}</span>
        <span className="video-placeholder__badge">Скоро</span>
      </div>
    </div>
  )
}
