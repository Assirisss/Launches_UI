import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axios from 'axios';
import './ExpertDetail.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function ExpertDetail() {
  const { expertId } = useParams();
  const navigate = useNavigate();
  const [expert, setExpert] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadExpert();
  }, [expertId]);

  const loadExpert = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/experts/${expertId}`);
      setExpert(response.data);
    } catch (err) {
      console.error('Error loading expert:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки эксперта';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleBack = () => {
    navigate('/expert-selection');
  };

  if (loading) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-loading">
          Загрузка информации об эксперте...
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-header">
          <button className="expert-detail-back-button" onClick={handleBack}>
            ← Назад к списку
          </button>
        </div>
        <div className="expert-detail-error">
          {error}
        </div>
      </div>
    );
  }

  if (!expert) {
    return (
      <div className="expert-detail-container">
        <div className="expert-detail-header">
          <button className="expert-detail-back-button" onClick={handleBack}>
            ← Назад к списку
          </button>
        </div>
        <div className="expert-detail-error">
          Эксперт не найден
        </div>
      </div>
    );
  }

  return (
    <div className="expert-detail-container">
      <div className="expert-detail-header">
        <button className="expert-detail-back-button" onClick={handleBack}>
          ← Назад к списку
        </button>
        <h2 className="expert-detail-title">{expert.name}</h2>
      </div>

      <div className="expert-detail-content">
        <div className="expert-detail-section">
          <h3 className="expert-detail-section-title">Основная информация</h3>
          <div className="expert-detail-info-grid">
            <div className="expert-detail-info-item">
              <label>Имя</label>
              <div className="expert-detail-info-value">{expert.name}</div>
            </div>
            {expert.description && (
              <div className="expert-detail-info-item expert-detail-description">
                <label>Описание</label>
                <div className="expert-detail-info-value">{expert.description}</div>
              </div>
            )}
            <div className="expert-detail-info-item">
              <label>ID</label>
              <div className="expert-detail-info-value expert-detail-id">{expert.id}</div>
            </div>
            <div className="expert-detail-info-item">
              <label>Создан</label>
              <div className="expert-detail-info-value">
                {new Date(expert.created_at).toLocaleString('ru-RU')}
              </div>
            </div>
            <div className="expert-detail-info-item">
              <label>Обновлен</label>
              <div className="expert-detail-info-value">
                {new Date(expert.updated_at).toLocaleString('ru-RU')}
              </div>
            </div>
          </div>
        </div>

        {/* Placeholder для будущего контента */}
        <div className="expert-detail-section">
          <h3 className="expert-detail-section-title">Дополнительная информация</h3>
          <div className="expert-detail-placeholder">
            <p>Здесь будет размещена дополнительная информация об эксперте</p>
            <p className="expert-detail-placeholder-hint">Функционал будет добавлен позже</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default ExpertDetail;
