import React, { useState, useEffect, useCallback } from 'react';
import { funnelAPI } from '../api/funnelAPI';
import ConfirmModal from './ConfirmModal';
import './Economics.css';

function Economics() {
  const [tab, setTab] = useState('leads');
  const [contacts, setContacts] = useState([]);
  const [stats, setStats] = useState({ total_leads: 0, total_purchased: 0, conversion_rate: 0, total_revenue: 0, not_purchased_count: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Inline add
  const [adding, setAdding] = useState(false);
  const [newContact, setNewContact] = useState({ name: '', contact: '', telegram: '', notes: '' });

  // Inline edit
  const [editingId, setEditingId] = useState(null);
  const [editData, setEditData] = useState({ name: '', contact: '', telegram: '', notes: '' });

  // Delete confirm
  const [deleteConfirm, setDeleteConfirm] = useState(null);

  // Purchase modal
  const [promoteId, setPromoteId] = useState(null);
  const [promoteAmount, setPromoteAmount] = useState('');

  const loadData = useCallback(async () => {
    try {
      const [contactsData, statsData] = await Promise.all([
        funnelAPI.getContacts(),
        funnelAPI.getStats(),
      ]);
      setContacts(contactsData);
      setStats(statsData);
    } catch (e) {
      console.error('Error loading funnel data:', e);
      setError('Ошибка загрузки данных');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  // CRUD handlers
  const handleAdd = async () => {
    if (!newContact.name.trim()) return;
    setError(null);
    try {
      await funnelAPI.createContact({
        name: newContact.name.trim(),
        contact: newContact.contact.trim() || null,
        telegram: newContact.telegram.trim() || null,
        notes: newContact.notes.trim() || null,
      });
      setNewContact({ name: '', contact: '', telegram: '', notes: '' });
      setAdding(false);
      await loadData();
    } catch (e) {
      setError('Ошибка при добавлении контакта');
    }
  };

  const handleUpdate = async (id) => {
    if (!editData.name.trim()) return;
    setError(null);
    try {
      await funnelAPI.updateContact(id, {
        name: editData.name.trim(),
        contact: editData.contact.trim() || null,
        telegram: editData.telegram.trim() || null,
        notes: editData.notes.trim() || null,
      });
      setEditingId(null);
      await loadData();
    } catch (e) {
      setError('Ошибка при обновлении');
    }
  };

  const handleDelete = (id) => {
    setDeleteConfirm(id);
  };

  const confirmDelete = async () => {
    const id = deleteConfirm;
    setDeleteConfirm(null);
    setError(null);
    try {
      await funnelAPI.deleteContact(id);
      await loadData();
    } catch (e) {
      setError('Ошибка при удалении');
    }
  };

  const handlePromote = async () => {
    const amount = parseFloat(promoteAmount);
    if (!amount || amount <= 0) return;
    setError(null);
    try {
      await funnelAPI.promoteToPurchase(promoteId, amount);
      setPromoteId(null);
      setPromoteAmount('');
      await loadData();
    } catch (e) {
      setError('Ошибка при переводе в покупки');
    }
  };

  const handleRevert = async (id) => {
    setError(null);
    try {
      await funnelAPI.revertToLead(id);
      await loadData();
    } catch (e) {
      setError('Ошибка при возврате в лиды');
    }
  };

  const startEdit = (c) => {
    setEditingId(c.id);
    setEditData({ name: c.name, contact: c.contact || '', telegram: c.telegram || '', notes: c.notes || '' });
  };

  // Filter for tabs
  const allContacts = contacts;
  const purchasedContacts = contacts.filter(c => c.stage === 'purchased');

  const formatMoney = (v) => {
    if (v == null) return '';
    return Number(v).toLocaleString('ru-RU');
  };

  if (loading) return <div className="economics-container"><div className="econ-loading">Загрузка...</div></div>;

  return (
    <div className="economics-container">
      <div className="economics-header">
        <h2>Экономика</h2>
      </div>

      {error && <div className="econ-error">{error}</div>}

      {/* Stats */}
      <div className="economics-stats">
        <div className="stat-card">
          <div className="stat-card-label">Всего лидов</div>
          <div className="stat-card-value">{stats.total_leads}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card-label">Покупок</div>
          <div className="stat-card-value">{stats.total_purchased}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card-label">Конверсия</div>
          <div className="stat-card-value conversion">{stats.conversion_rate}%</div>
        </div>
        <div className="stat-card">
          <div className="stat-card-label">Выручка</div>
          <div className="stat-card-value revenue">{formatMoney(stats.total_revenue)} ₽</div>
        </div>
        <div className="stat-card">
          <div className="stat-card-label">Не купили</div>
          <div className="stat-card-value">{stats.not_purchased_count}</div>
        </div>
      </div>

      {/* Sub-tabs */}
      <nav className="economics-nav">
        <button className={tab === 'leads' ? 'active' : ''} onClick={() => setTab('leads')}>
          Анкета при записи
        </button>
        <button className={tab === 'purchases' ? 'active' : ''} onClick={() => setTab('purchases')}>
          Покупки
        </button>
      </nav>

      {/* Content */}
      {tab === 'leads' && (
        <>
          <button className="econ-add-btn" onClick={() => setAdding(!adding)}>
            {adding ? 'Отмена' : '+ Добавить контакт'}
          </button>

          {allContacts.length === 0 && !adding ? (
            <div className="econ-empty"><p>Нет контактов. Добавьте первого!</p></div>
          ) : (
            <table className="econ-table">
              <thead>
                <tr>
                  <th>Имя</th>
                  <th>Контакт</th>
                  <th>Telegram</th>
                  <th>Заметки</th>
                  <th>Статус</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {adding && (
                  <tr className="econ-add-row">
                    <td><input placeholder="Имя *" value={newContact.name} onChange={e => setNewContact({...newContact, name: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleAdd()} autoFocus /></td>
                    <td><input placeholder="Тел/Email" value={newContact.contact} onChange={e => setNewContact({...newContact, contact: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleAdd()} /></td>
                    <td><input placeholder="@username" value={newContact.telegram} onChange={e => setNewContact({...newContact, telegram: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleAdd()} /></td>
                    <td><input placeholder="Заметки" value={newContact.notes} onChange={e => setNewContact({...newContact, notes: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleAdd()} /></td>
                    <td></td>
                    <td>
                      <div className="econ-actions">
                        <button onClick={handleAdd}>Сохранить</button>
                        <button onClick={() => setAdding(false)}>Отмена</button>
                      </div>
                    </td>
                  </tr>
                )}
                {allContacts.map(c => (
                  <tr key={c.id}>
                    {editingId === c.id ? (
                      <>
                        <td><input className="econ-edit-input" value={editData.name} onChange={e => setEditData({...editData, name: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleUpdate(c.id)} autoFocus /></td>
                        <td><input className="econ-edit-input" value={editData.contact} onChange={e => setEditData({...editData, contact: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleUpdate(c.id)} /></td>
                        <td><input className="econ-edit-input" value={editData.telegram} onChange={e => setEditData({...editData, telegram: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleUpdate(c.id)} /></td>
                        <td><input className="econ-edit-input" value={editData.notes} onChange={e => setEditData({...editData, notes: e.target.value})} onKeyDown={e => e.key === 'Enter' && handleUpdate(c.id)} /></td>
                        <td>{c.stage === 'purchased' && <span className="badge-purchased">Купил</span>}</td>
                        <td>
                          <div className="econ-actions">
                            <button onClick={() => handleUpdate(c.id)}>OK</button>
                            <button onClick={() => setEditingId(null)}>Отмена</button>
                          </div>
                        </td>
                      </>
                    ) : (
                      <>
                        <td>{c.name}</td>
                        <td>{c.contact || '—'}</td>
                        <td>{c.telegram || '—'}</td>
                        <td>{c.notes || '—'}</td>
                        <td>
                          {c.stage === 'purchased'
                            ? <span className="badge-purchased">Купил {c.purchase_amount ? `${formatMoney(c.purchase_amount)} ₽` : ''}</span>
                            : ''}
                        </td>
                        <td>
                          <div className="econ-actions">
                            <button onClick={() => startEdit(c)} title="Редактировать">Ред.</button>
                            {c.stage !== 'purchased' && (
                              <button className="promote-btn" onClick={() => { setPromoteId(c.id); setPromoteAmount(''); }} title="Перевести в покупки">Купил</button>
                            )}
                            {c.stage === 'purchased' && (
                              <button className="revert-btn" onClick={() => handleRevert(c.id)} title="Вернуть в лиды">Вернуть</button>
                            )}
                            <button className="delete-btn" onClick={() => handleDelete(c.id)} title="Удалить">Удалить</button>
                          </div>
                        </td>
                      </>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}

      {tab === 'purchases' && (
        <>
          {purchasedContacts.length === 0 ? (
            <div className="econ-empty"><p>Пока нет покупок</p></div>
          ) : (
            <table className="econ-table">
              <thead>
                <tr>
                  <th>Имя</th>
                  <th>Контакт</th>
                  <th>Telegram</th>
                  <th>Сумма</th>
                  <th>Заметки</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {purchasedContacts.map(c => (
                  <tr key={c.id}>
                    <td>{c.name}</td>
                    <td>{c.contact || '—'}</td>
                    <td>{c.telegram || '—'}</td>
                    <td style={{fontWeight: 600, color: '#30d158'}}>{formatMoney(c.purchase_amount)} ₽</td>
                    <td>{c.notes || '—'}</td>
                    <td>
                      <div className="econ-actions">
                        <button onClick={() => startEdit(c)} title="Редактировать">Ред.</button>
                        <button className="revert-btn" onClick={() => handleRevert(c.id)} title="Вернуть в лиды">Вернуть</button>
                        <button className="delete-btn" onClick={() => handleDelete(c.id)} title="Удалить">Удалить</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}

      {/* Purchase amount modal */}
      {promoteId && (
        <div className="econ-modal-overlay" onClick={() => setPromoteId(null)}>
          <div className="econ-modal" onClick={e => e.stopPropagation()}>
            <h3>Сумма покупки</h3>
            <label>Введите сумму (₽)</label>
            <input
              type="number"
              min="1"
              step="any"
              placeholder="0"
              value={promoteAmount}
              onChange={e => setPromoteAmount(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handlePromote()}
              autoFocus
            />
            <div className="econ-modal-actions">
              <button className="cancel-btn" onClick={() => setPromoteId(null)}>Отмена</button>
              <button className="confirm-btn" onClick={handlePromote} disabled={!promoteAmount || parseFloat(promoteAmount) <= 0}>
                Подтвердить
              </button>
            </div>
          </div>
        </div>
      )}
      <ConfirmModal
        open={deleteConfirm !== null}
        title="Удаление контакта"
        message="Удалить контакт?"
        confirmText="Удалить"
        danger
        onConfirm={confirmDelete}
        onCancel={() => setDeleteConfirm(null)}
      />
    </div>
  );
}

export default Economics;
