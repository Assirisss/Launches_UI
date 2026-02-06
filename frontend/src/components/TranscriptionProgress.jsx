import React from 'react';
import './TranscriptionProgress.css';

const TranscriptionProgress = ({ progress, onCancel }) => {
  // Определение этапов
  const stages = [
    { number: 0, name: 'Извлечение аудио', icon: '🎬', key: 'stage_0_video_extract' },
    { number: 1, name: 'Оптимизация аудио', icon: '🔧', key: 'stage_normalize' },
    { number: 2, name: 'Разбиение файла', icon: '✂️', key: 'stage_1_splitting' },
    { number: 3, name: 'Транскрибация', icon: '🎤', key: 'stage_2_transcribing' },
    { number: 4, name: 'Объединение', icon: '🔗', key: 'stage_3_merging' }
  ];

  // Определяем текущий этап
  const currentStageNumber = progress.stageNumber;

  return (
    <div className="transcription-progress">
      {/* Этапы (индикаторы) */}
      <div className="stages-indicators">
        {stages.map(stage => {
          const isActive = currentStageNumber === stage.number;
          const isCompleted = currentStageNumber > stage.number;
          const isUpcoming = currentStageNumber < stage.number;

          return (
            <div
              key={stage.number}
              className={`stage-indicator ${
                isActive ? 'active' : ''
              } ${
                isCompleted ? 'completed' : ''
              } ${
                isUpcoming ? 'upcoming' : ''
              }`}
            >
              <div className="stage-icon">{stage.icon}</div>
              <div className="stage-label">{stage.name}</div>
              {isCompleted && (
                <div className="stage-checkmark">✓</div>
              )}
            </div>
          );
        })}
      </div>

      {/* Текущий этап - детальная информация */}
      <div className="current-stage-details">
        <h3 className="stage-title">{progress.stageName}</h3>

        {/* Прогресс бар */}
        <div className="progress-bar-container">
          <div className="progress-bar">
            <div
              className="progress-fill"
              style={{ width: `${progress.percent}%` }}
            >
              <span className="progress-percent">{progress.percent}%</span>
            </div>
          </div>
        </div>

        {/* Сообщение */}
        <div className="progress-message">
          {progress.message}
        </div>

        {/* Прогресс по частям (для этапа транскрибации) */}
        {progress.totalChunks > 0 && (
          <div className="chunks-progress">
            <div className="chunks-info">
              <span className="chunks-label">Обработка частей:</span>
              <span className="chunks-counter">
                {progress.currentChunk || 0} / {progress.totalChunks}
              </span>
            </div>
            <div className="chunks-bar">
              <div
                className="chunks-fill"
                style={{
                  width: `${((progress.currentChunk || 0) / progress.totalChunks) * 100}%`
                }}
              />
            </div>
          </div>
        )}
      </div>

      {/* Кнопка отмены */}
      <div className="progress-actions">
        <button
          className="btn-cancel"
          onClick={onCancel}
          title="Отменить транскрибацию"
        >
          ✕ Отменить
        </button>
      </div>
    </div>
  );
};

export default TranscriptionProgress;
