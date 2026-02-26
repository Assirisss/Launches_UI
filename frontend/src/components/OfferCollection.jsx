import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import TelegramPreview from './TelegramPreview';
import './OfferCollection.css';

const API_BASE_URL = import.meta.env.VITE_API_URL || '';

function OfferCollection() {
  const navigate = useNavigate();
  const [offers, setOffers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showAddModal, setShowAddModal] = useState(false);
  const [editingOffer, setEditingOffer] = useState(null);
  const [formData, setFormData] = useState({
    title: '',
    content: ''
  });

  // Load offers on component mount
  useEffect(() => {
    loadOffers();
  }, []);

  const loadOffers = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await axios.get(`${API_BASE_URL}/api/v1/offers`);
      setOffers(response.data || []);
    } catch (err) {
      console.error('Error loading offers:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка загрузки офферов';
      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  const handleAddOffer = () => {
    setFormData({
      title: '',
      content: ''
    });
    setEditingOffer(null);
    setShowAddModal(true);
  };

  const handleEditOffer = (offer) => {
    setFormData({
      title: offer.title || '',
      content: offer.content || ''
    });
    setEditingOffer(offer);
    setShowAddModal(true);
  };

  const handleDeleteOffer = async (offerId) => {
    if (!window.confirm('Вы уверены, что хотите удалить этот оффер?')) {
      return;
    }

    try {
      await axios.delete(`${API_BASE_URL}/api/v1/offers/${offerId}`);
      // Reload offers after deletion
      await loadOffers();
    } catch (err) {
      console.error('Error deleting offer:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка удаления оффера';
      setError(errorMsg);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!formData.title.trim()) {
      setError('Название оффера обязательно');
      return;
    }

    if (!formData.content.trim()) {
      setError('Текст оффера обязателен');
      return;
    }

    try {
      const offerData = {
        title: formData.title.trim(),
        content: formData.content.trim(),
      };

      if (editingOffer) {
        // Update existing offer
        await axios.put(`${API_BASE_URL}/api/v1/offers/${editingOffer.id}`, offerData);
      } else {
        // Create new offer
        await axios.post(`${API_BASE_URL}/api/v1/offers`, offerData);
      }

      setShowAddModal(false);
      setFormData({
        title: '',
        content: ''
      });
      setEditingOffer(null);
      setError(null);
      await loadOffers();
    } catch (err) {
      console.error('Error saving offer:', err);
      const errorMsg = err.response?.data?.detail || err.message || 'Ошибка сохранения оффера';
      setError(errorMsg);
    }
  };

  const handleCancel = () => {
    setShowAddModal(false);
    setFormData({
      title: '',
      content: ''
    });
    setEditingOffer(null);
    setError(null);
  };

  const formatDate = (dateString) => {
    const date = new Date(dateString);
    return date.toLocaleString('ru-RU', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  return (
    <div className="offer-collection-container">
      <div className="offer-collection-header">
        <div className="offer-header-left">
          <button className="offer-back-button" onClick={() => navigate('/expert-selection')}>
            ← Назад
          </button>
          <h2>💼 Коллекция офферов</h2>
        </div>
        <button
          className="offer-add-button"
          onClick={handleAddOffer}
        >
          + Добавить оффер
        </button>
      </div>

      <div className="offer-collection-content">
        {error && !showAddModal && (
          <div className="offer-error-message">
            {error}
          </div>
        )}

        {loading && offers.length === 0 ? (
          <div className="offer-loading">
            Загрузка офферов...
          </div>
        ) : offers.length === 0 ? (
          <div className="offer-empty-state">
            <p>Офферы не добавлены</p>
            <p className="offer-empty-hint">Нажмите "Добавить оффер" чтобы начать</p>
          </div>
        ) : (
          <div className="offer-table-wrapper">
            <table className="offer-table">
              <thead>
                <tr>
                  <th className="offer-table-header">Название</th>
                  <th className="offer-table-header">Текст</th>
                  <th className="offer-table-header">Дата создания</th>
                  <th className="offer-table-header offer-table-actions">Действия</th>
                </tr>
              </thead>
              <tbody>
                {offers.map((offer) => (
                  <tr
                    key={offer.id}
                    className="offer-table-row"
                    onClick={() => handleEditOffer(offer)}
                  >
                    <td className="offer-table-cell offer-table-title">
                      {offer.title}
                    </td>
                    <td className="offer-table-cell offer-table-content">
                      {offer.content.length > 100
                        ? offer.content.substring(0, 100) + '...'
                        : offer.content}
                    </td>
                    <td className="offer-table-cell offer-table-date">
                      {formatDate(offer.created_at)}
                    </td>
                    <td className="offer-table-cell offer-table-actions-cell" onClick={(e) => e.stopPropagation()}>
                      <button
                        className="offer-action-button offer-delete-button"
                        onClick={() => handleDeleteOffer(offer.id)}
                        title="Удалить"
                      >
                        🗑️
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add/Edit Modal */}
      {showAddModal && (
        <div className="offer-modal-overlay" onClick={handleCancel}>
          <div className="offer-modal offer-modal-large" onClick={(e) => e.stopPropagation()}>
            <div className="offer-modal-header">
              <h3>{editingOffer ? 'Редактировать оффер' : 'Добавить оффер'}</h3>
              <button className="offer-modal-close" onClick={handleCancel}>×</button>
            </div>

            <form onSubmit={handleSubmit} className="offer-modal-form">
              {error && (
                <div className="offer-error-message">
                  {error}
                </div>
              )}

              <div className="offer-form-group">
                <label htmlFor="offer-title">Название *</label>
                <input
                  type="text"
                  id="offer-title"
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                  placeholder="Введите название оффера"
                  required
                />
              </div>

              <div className="offer-content-wrapper">
                <div className="offer-content-left">
                  <label htmlFor="offer-content">Текст оффера *</label>
                  <textarea
                    id="offer-content"
                    value={formData.content}
                    onChange={(e) => setFormData({ ...formData, content: e.target.value })}
                    placeholder={`Введите текст оффера с Telegram форматированием:
*жирный* или **жирный**
_курсив_ или __курсив__
\`код\`
[ссылка](https://example.com)`}
                    rows={20}
                    required
                  />
                </div>
                <div className="offer-content-right">
                  <label>Предпросмотр Telegram</label>
                  <TelegramPreview text={formData.content} />
                </div>
              </div>

              <div className="offer-modal-actions">
                <button type="button" className="offer-cancel-button" onClick={handleCancel}>
                  Отмена
                </button>
                <button type="submit" className="offer-submit-button">
                  {editingOffer ? 'Сохранить' : 'Добавить'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default OfferCollection;

