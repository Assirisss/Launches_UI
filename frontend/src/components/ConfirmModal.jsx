import React, { useEffect } from 'react';
import ReactDOM from 'react-dom';
import './ConfirmModal.css';

function ConfirmModal({
  open,
  title,
  message,
  onConfirm,
  onCancel,
  confirmText = 'Удалить',
  cancelText = 'Отмена',
  danger = false,
}) {
  useEffect(() => {
    if (!open) return;
    const handleKey = (e) => {
      if (e.key === 'Escape') onCancel();
    };
    document.addEventListener('keydown', handleKey);
    return () => document.removeEventListener('keydown', handleKey);
  }, [open, onCancel]);

  if (!open) return null;

  return ReactDOM.createPortal(
    <div className="cm-overlay" onClick={onCancel}>
      <div className="cm-dialog" onClick={(e) => e.stopPropagation()}>
        {title && <div className="cm-title">{title}</div>}
        {message && <div className="cm-message">{message}</div>}
        <div className="cm-actions">
          <button className="cm-btn cancel" onClick={onCancel}>
            {cancelText}
          </button>
          <button
            className={`cm-btn ${danger ? 'danger' : 'confirm'}`}
            onClick={onConfirm}
          >
            {confirmText}
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
}

export default ConfirmModal;
