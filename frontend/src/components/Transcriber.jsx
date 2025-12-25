import React, { useState } from 'react';
import AudioTranscriber from './AudioTranscriber';
import VideoTranscriber from './VideoTranscriber';
import './Transcriber.css';

function Transcriber() {
  const [mode, setMode] = useState('audio'); // 'audio' or 'video'

  return (
    <div className="transcriber-container">
      <div className="transcriber-header">
        <h2>🎤 Транскрибация</h2>
        <div className="transcriber-mode-toggle">
          <button
            className={`mode-btn ${mode === 'audio' ? 'active' : ''}`}
            onClick={() => setMode('audio')}
          >
            🎙️ Аудио
          </button>
          <button
            className={`mode-btn ${mode === 'video' ? 'active' : ''}`}
            onClick={() => setMode('video')}
          >
            🎬 Видео
          </button>
        </div>
      </div>
      <div className="transcriber-content">
        {mode === 'audio' ? <AudioTranscriber /> : <VideoTranscriber />}
      </div>
    </div>
  );
}

export default Transcriber;

