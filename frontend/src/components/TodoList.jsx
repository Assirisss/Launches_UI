import React, { useState, useEffect, useRef } from 'react';
import { todosAPI } from '../api/todos';

export default function TodoList() {
  const [todos, setTodos] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newTitle, setNewTitle] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [editingTitle, setEditingTitle] = useState('');
  const editRef = useRef(null);
  const addRef = useRef(null);

  useEffect(() => {
    loadTodos();
  }, []);

  useEffect(() => {
    if (editingId && editRef.current) {
      editRef.current.focus();
      editRef.current.select();
    }
  }, [editingId]);

  async function loadTodos() {
    try {
      setLoading(true);
      const data = await todosAPI.getTodos();
      setTodos(data);
    } catch (e) {
      console.error('Failed to load todos', e);
    } finally {
      setLoading(false);
    }
  }

  async function handleAddInline() {
    const title = newTitle.trim();
    if (!title) return;
    try {
      const todo = await todosAPI.createTodo(title);
      setTodos(prev => [...prev, todo]);
      setNewTitle('');
      addRef.current?.focus();
    } catch (e) {
      console.error('Failed to create todo', e);
    }
  }

  async function handleToggle(id) {
    try {
      const updated = await todosAPI.toggleTodo(id);
      setTodos(prev => prev.map(t => t.id === id ? updated : t));
    } catch (e) {
      console.error('Failed to toggle todo', e);
    }
  }

  async function handleDelete(id) {
    try {
      await todosAPI.deleteTodo(id);
      setTodos(prev => prev.filter(t => t.id !== id));
    } catch (e) {
      console.error('Failed to delete todo', e);
    }
  }

  function startEdit(todo) {
    setEditingId(todo.id);
    setEditingTitle(todo.title);
  }

  async function commitEdit(id) {
    const title = editingTitle.trim();
    if (!title) {
      cancelEdit();
      return;
    }
    try {
      const updated = await todosAPI.updateTodo(id, { title });
      setTodos(prev => prev.map(t => t.id === id ? updated : t));
    } catch (e) {
      console.error('Failed to update todo', e);
    } finally {
      setEditingId(null);
    }
  }

  function cancelEdit() {
    setEditingId(null);
    setEditingTitle('');
  }

  const pending = todos.filter(t => !t.completed);
  const done = todos.filter(t => t.completed);

  return (
    <div className="todo-list">
      <div className="todo-header">
        <h3 className="todo-title">Задачи</h3>
        {!loading && <span className="todo-count">{pending.length}</span>}
      </div>

      {loading ? (
        <div className="todo-loading">
          {[1, 2, 3].map(i => <div key={i} className="todo-skeleton" />)}
        </div>
      ) : (
        <div className="todo-items">
          {pending.map(todo => (
            <TodoItem
              key={todo.id}
              todo={todo}
              isEditing={editingId === todo.id}
              editingTitle={editingTitle}
              editRef={editRef}
              onToggle={handleToggle}
              onDelete={handleDelete}
              onStartEdit={startEdit}
              onCommitEdit={commitEdit}
              onCancelEdit={cancelEdit}
              onEditTitleChange={setEditingTitle}
            />
          ))}

          {/* Ghost row — always visible for inline creation */}
          <div className="todo-item todo-item--ghost">
            <span className="todo-checkbox todo-checkbox--empty" />
            <input
              ref={addRef}
              className="todo-ghost-input"
              placeholder="Новая задача..."
              value={newTitle}
              onChange={e => setNewTitle(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter') handleAddInline();
                if (e.key === 'Escape') setNewTitle('');
              }}
            />
          </div>

          {done.length > 0 && (
            <div className="todo-done-section">
              <div className="todo-done-label">Выполнено ({done.length})</div>
              {done.map(todo => (
                <TodoItem
                  key={todo.id}
                  todo={todo}
                  isEditing={editingId === todo.id}
                  editingTitle={editingTitle}
                  editRef={editRef}
                  onToggle={handleToggle}
                  onDelete={handleDelete}
                  onStartEdit={startEdit}
                  onCommitEdit={commitEdit}
                  onCancelEdit={cancelEdit}
                  onEditTitleChange={setEditingTitle}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function TodoItem({ todo, isEditing, editingTitle, editRef, onToggle, onDelete, onStartEdit, onCommitEdit, onCancelEdit, onEditTitleChange }) {
  return (
    <div className={`todo-item ${todo.completed ? 'todo-item--done' : ''}`}>
      <button
        className={`todo-checkbox ${todo.completed ? 'todo-checkbox--checked' : ''}`}
        onClick={() => onToggle(todo.id)}
        aria-label="Отметить выполненным"
      >
        {todo.completed && <span>✓</span>}
      </button>

      {isEditing ? (
        <input
          ref={editRef}
          className="todo-edit-input"
          value={editingTitle}
          onChange={e => onEditTitleChange(e.target.value)}
          onBlur={() => onCommitEdit(todo.id)}
          onKeyDown={e => {
            if (e.key === 'Enter') onCommitEdit(todo.id);
            if (e.key === 'Escape') onCancelEdit();
          }}
        />
      ) : (
        <span
          className={`todo-text ${todo.completed ? 'todo-text--done' : ''}`}
          onClick={() => !todo.completed && onStartEdit(todo)}
        >
          {todo.title}
        </span>
      )}

      <button
        className="todo-delete-btn"
        onClick={() => onDelete(todo.id)}
        aria-label="Удалить"
      >
        ×
      </button>
    </div>
  );
}
