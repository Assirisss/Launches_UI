import React, { useState, useEffect } from 'react';
import groupsAPI from '../api/groups';
import { authAPI } from '../api/auth';

function GroupManagement() {
  const [group, setGroup] = useState(null);
  const [members, setMembers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [groupName, setGroupName] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const [codeCopied, setCodeCopied] = useState(false);

  // Super admin: all groups
  const [allGroups, setAllGroups] = useState([]);
  const user = authAPI.getUser();
  const isSuperAdmin = user?.role === 'super_admin';

  useEffect(() => {
    loadGroup();
    if (isSuperAdmin) {
      loadAllGroups();
    }
  }, []);

  const loadGroup = async () => {
    try {
      setLoading(true);
      const data = await groupsAPI.getMyGroup();
      setGroup(data);
      if (data?.id) {
        const membersData = await groupsAPI.getGroupMembers(data.id);
        setMembers(membersData.members || []);
      }
    } catch (e) {
      if (e.response?.status !== 404) {
        console.error('Error loading group:', e);
      }
    } finally {
      setLoading(false);
    }
  };

  const loadAllGroups = async () => {
    try {
      const data = await groupsAPI.listAllGroups();
      setAllGroups(data.groups || []);
    } catch (e) {
      console.error('Error loading all groups:', e);
    }
  };

  const handleCreateGroup = async () => {
    if (!groupName.trim()) {
      setError('Введите название группы');
      return;
    }
    try {
      setCreating(true);
      setError(null);
      const newGroup = await groupsAPI.createGroup(groupName.trim());
      setGroup(newGroup);
      setGroupName('');
      setSuccess('Группа создана!');
      setTimeout(() => setSuccess(null), 3000);
      // Reload to get members
      await loadGroup();
      if (isSuperAdmin) await loadAllGroups();
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка создания группы');
    } finally {
      setCreating(false);
    }
  };

  const handleCopyCode = () => {
    if (group?.invite_code) {
      navigator.clipboard.writeText(group.invite_code);
      setCodeCopied(true);
      setTimeout(() => setCodeCopied(false), 2000);
    }
  };

  const handleRegenerateCode = async () => {
    if (!group?.id) return;
    if (!window.confirm('Старый инвайт-код перестанет работать. Продолжить?')) return;
    try {
      setError(null);
      const result = await groupsAPI.regenerateInviteCode(group.id);
      setGroup(prev => ({ ...prev, invite_code: result.invite_code }));
      setSuccess('Инвайт-код обновлён');
      setTimeout(() => setSuccess(null), 3000);
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка обновления кода');
    }
  };

  const handleRemoveMember = async (userId, username) => {
    if (!window.confirm(`Удалить участника ${username} из группы?`)) return;
    try {
      setError(null);
      await groupsAPI.removeMember(group.id, userId);
      setSuccess(`Участник ${username} удалён`);
      setTimeout(() => setSuccess(null), 3000);
      await loadGroup();
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка удаления участника');
    }
  };

  const handleDeleteGroup = async (groupId) => {
    if (!window.confirm('Удалить группу? Все участники будут отвязаны.')) return;
    try {
      setError(null);
      await groupsAPI.deleteGroup(groupId);
      setSuccess('Группа удалена');
      setTimeout(() => setSuccess(null), 3000);
      if (isSuperAdmin) await loadAllGroups();
      await loadGroup();
    } catch (e) {
      setError(e.response?.data?.detail || 'Ошибка удаления группы');
    }
  };

  if (loading) {
    return <div className="admin-panel-loading-small">Загрузка данных группы...</div>;
  }

  return (
    <div className="admin-panel-section">
      <h2>Управление группой</h2>

      {error && (
        <div className="admin-panel-alert admin-panel-alert-error">{error}</div>
      )}
      {success && (
        <div className="admin-panel-alert admin-panel-alert-success">{success}</div>
      )}

      {/* No group yet - create form */}
      {!group && (
        <div className="admin-panel-role-form">
          <h3>Создать группу</h3>
          <p className="admin-panel-description">
            Создайте группу, чтобы управлять участниками и настраивать промпты и материалы для них.
          </p>
          <div className="admin-panel-field">
            <label htmlFor="group-name">Название группы:</label>
            <input
              id="group-name"
              type="text"
              className="admin-panel-input"
              value={groupName}
              onChange={(e) => setGroupName(e.target.value)}
              placeholder="Например: Команда Запуск 2026"
              disabled={creating}
            />
          </div>
          <div className="admin-panel-actions">
            <button
              className="admin-panel-save-btn"
              onClick={handleCreateGroup}
              disabled={creating || !groupName.trim()}
            >
              {creating ? 'Создание...' : 'Создать группу'}
            </button>
          </div>
        </div>
      )}

      {/* Group exists */}
      {group && (
        <>
          {/* Invite code section */}
          <div className="admin-panel-role-form" style={{ marginBottom: '24px' }}>
            <h3>{group.name}</h3>
            <div className="admin-panel-field">
              <label>Инвайт-код для участников:</label>
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                <code style={{
                  fontSize: '20px',
                  letterSpacing: '3px',
                  padding: '8px 16px',
                  background: 'var(--bg-tertiary, #2a2a2a)',
                  borderRadius: '8px',
                  fontWeight: 'bold',
                  userSelect: 'all'
                }}>
                  {group.invite_code}
                </code>
                <button
                  className="admin-panel-reset-btn"
                  onClick={handleCopyCode}
                  style={{ minWidth: 'auto', padding: '8px 12px' }}
                >
                  {codeCopied ? 'Скопировано!' : 'Копировать'}
                </button>
                <button
                  className="admin-panel-reset-btn"
                  onClick={handleRegenerateCode}
                  style={{ minWidth: 'auto', padding: '8px 12px' }}
                >
                  Обновить код
                </button>
              </div>
              <small className="admin-panel-hint">
                Поделитесь этим кодом с участниками. Они введут его в Настройках, чтобы присоединиться.
              </small>
            </div>
          </div>

          {/* Members list */}
          <div className="admin-panel-materials-list">
            <h3>Участники группы ({members.length})</h3>
            {members.length === 0 ? (
              <div className="admin-panel-empty">
                <p>В группе пока нет участников</p>
              </div>
            ) : (
              <div className="admin-panel-materials-table">
                <table>
                  <thead>
                    <tr>
                      <th>Пользователь</th>
                      <th>Email</th>
                      <th>Роль</th>
                      <th>Действия</th>
                    </tr>
                  </thead>
                  <tbody>
                    {members.map((member) => (
                      <tr key={member.id}>
                        <td className="admin-panel-material-name">
                          <span className="material-icon">
                            {member.id === group.owner_id ? '👑' : '👤'}
                          </span>
                          {member.username}
                        </td>
                        <td>{member.email}</td>
                        <td>
                          <span className={`user-role-badge user-role-${member.role}`}>
                            {member.role === 'super_admin' ? 'Супер админ' :
                             member.role === 'admin' ? 'Администратор' :
                             member.role === 'pro' ? 'Pro' : 'Пользователь'}
                          </span>
                        </td>
                        <td>
                          {member.id !== group.owner_id && member.id !== user?.id && (
                            <button
                              className="admin-panel-delete-material-btn"
                              onClick={() => handleRemoveMember(member.id, member.username)}
                            >
                              Удалить
                            </button>
                          )}
                          {member.id === group.owner_id && (
                            <span style={{ color: 'var(--text-muted)', fontSize: '12px' }}>Владелец</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {/* Super admin: all groups */}
      {isSuperAdmin && allGroups.length > 0 && (
        <div className="admin-panel-materials-list" style={{ marginTop: '32px' }}>
          <h3>Все группы в системе ({allGroups.length})</h3>
          <div className="admin-panel-materials-table">
            <table>
              <thead>
                <tr>
                  <th>Название</th>
                  <th>Инвайт-код</th>
                  <th>Участников</th>
                  <th>Дата создания</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {allGroups.map((g) => (
                  <tr key={g.id}>
                    <td className="admin-panel-material-name">
                      <span className="material-icon">👥</span>
                      {g.name}
                    </td>
                    <td><code>{g.invite_code}</code></td>
                    <td>{g.member_count}</td>
                    <td>{new Date(g.created_at).toLocaleDateString('ru-RU', {
                      year: 'numeric',
                      month: 'short',
                      day: 'numeric'
                    })}</td>
                    <td>
                      <button
                        className="admin-panel-delete-material-btn"
                        onClick={() => handleDeleteGroup(g.id)}
                      >
                        Удалить
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default GroupManagement;
