import React, { useState, useEffect, useCallback } from 'react';
import DatePicker from './DatePicker';
import ConfirmModal from './ConfirmModal';

function ContentPlanSidePanel({ mode, formData, setFormData, onSave, onDelete, onClose }) {
  const [isOpen, setIsOpen] = useState(false);
  const [isClosing, setIsClosing] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);

  // Slide in on mount
  useEffect(() => {
    requestAnimationFrame(() => setIsOpen(true));
  }, []);

  const handleClose = useCallback(() => {
    if (isClosing) return;
    setIsClosing(true);
    setIsOpen(false);
    setTimeout(() => {
      onClose();
    }, 280);
  }, [isClosing, onClose]);

  // Escape key
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') handleClose();
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [handleClose]);

  const handleSave = () => {
    if (!formData.title.trim() || !formData.text.trim() || !formData.publish_date) return;
    onSave();
  };

  const handleDelete = () => {
    setShowDeleteConfirm(true);
  };

  const confirmDelete = () => {
    setShowDeleteConfirm(false);
    onDelete();
  };

  const isEdit = mode === 'edit';
  const canSave = formData.title.trim() && formData.text.trim() && formData.publish_date;

  return (
    <>
      <div
        className={`cp2-panel-overlay ${isOpen && !isClosing ? 'open' : ''}`}
        onClick={handleClose}
      />
      <div className={`cp2-side-panel ${isOpen && !isClosing ? 'open' : ''} ${isClosing ? 'closing' : ''}`}>
        <div className="cp2-panel-header">
          <h2>{isEdit ? 'Редактировать' : 'Новый пост'}</h2>
          <button className="cp2-panel-close" onClick={handleClose}>
            ✕
          </button>
        </div>

        <div className="cp2-panel-body">
          <div className="cp2-field">
            <label>Заголовок</label>
            <input
              type="text"
              value={formData.title}
              onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              placeholder="Название поста"
              autoFocus
            />
          </div>

          <div className="cp2-field">
            <label>Дата публикации</label>
            <DatePicker
              value={formData.publish_date}
              onChange={(e) => setFormData({ ...formData, publish_date: e.target.value })}
            />
          </div>

          <div className="cp2-field">
            <label>Текст поста</label>
            <textarea
              value={formData.text}
              onChange={(e) => setFormData({ ...formData, text: e.target.value })}
              placeholder="Напишите текст поста..."
              rows="8"
            />
          </div>

          {formData.text.trim() && (
            <div className="cp2-preview">
              <div className="cp2-preview-label">Превью</div>
              <div className="cp2-preview-text">
                {formData.text.length > 300
                  ? formData.text.substring(0, 300) + '...'
                  : formData.text}
              </div>
            </div>
          )}
          {!formData.text.trim() && (
            <div className="cp2-preview">
              <div className="cp2-preview-label">Превью</div>
              <div className="cp2-preview-empty">Начните вводить текст...</div>
            </div>
          )}
        </div>

        <div className="cp2-panel-footer">
          <div className="cp2-panel-footer-left">
            {isEdit && (
              <button className="cp2-btn-delete" onClick={handleDelete}>
                Удалить
              </button>
            )}
          </div>
          <div className="cp2-panel-footer-right">
            <button className="cp2-btn-cancel" onClick={handleClose}>
              Отмена
            </button>
            <button
              className="cp2-btn-save"
              onClick={handleSave}
              disabled={!canSave}
              style={{ opacity: canSave ? 1 : 0.4, cursor: canSave ? 'pointer' : 'not-allowed' }}
            >
              {isEdit ? 'Сохранить' : 'Создать'}
            </button>
          </div>
        </div>
      </div>
      <ConfirmModal
        open={showDeleteConfirm}
        title="Удаление поста"
        message="Удалить этот пост?"
        confirmText="Удалить"
        danger
        onConfirm={confirmDelete}
        onCancel={() => setShowDeleteConfirm(false)}
      />
    </>
  );
}

export default ContentPlanSidePanel;
