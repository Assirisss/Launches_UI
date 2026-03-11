import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { SigmaContainer, useRegisterEvents, useSigma, useSetSettings } from '@react-sigma/core';
import { useLayoutForceAtlas2 } from '@react-sigma/layout-forceatlas2';
import { EdgeArrowProgram, NodePointProgram, NodeCircleProgram } from 'sigma/rendering';
import { NodeBorderProgram } from '@sigma/node-border';
import { EdgeCurvedArrowProgram, createEdgeCurveProgram } from '@sigma/edge-curve';
import { UndirectedGraph } from 'graphology';
import { graphAPI } from '../api/lightrag';
import { brandVoiceAPI } from '../api/brandVoice';
import { resolveNodeColor, DEFAULT_NODE_COLOR } from '../utils/graphColor';
import DocumentsManager from './DocumentsManager';
import './KnowledgeGraph.css';
import './ExpertWorkspace.css';

import '@react-sigma/core/lib/style.css';

// Константы из LightRAG
const MIN_NODE_SIZE = 4;
const MAX_NODE_SIZE = 20;
const MIN_EDGE_SIZE = 1;
const MAX_EDGE_SIZE = 5;
const NODE_BORDER_COLOR = '#EEEEEE';
const NODE_BORDER_SIZE = 0.2;

// Компонент для обработки событий графа (как в LightRAG)
const GraphEvents = () => {
  const registerEvents = useRegisterEvents();
  const sigma = useSigma();
  const [draggedNode, setDraggedNode] = useState(null);

  useEffect(() => {
    registerEvents({
      downNode: (e) => {
        setDraggedNode(e.node);
        sigma.getGraph().setNodeAttribute(e.node, 'highlighted', true);
      },
      mousemovebody: (e) => {
        if (!draggedNode) return;
        const pos = sigma.viewportToGraph(e);
        sigma.getGraph().setNodeAttribute(draggedNode, 'x', pos.x);
        sigma.getGraph().setNodeAttribute(draggedNode, 'y', pos.y);
        e.preventSigmaDefault();
        e.original.preventDefault();
        e.original.stopPropagation();
      },
      mouseup: () => {
        if (draggedNode) {
          setDraggedNode(null);
          sigma.getGraph().removeNodeAttribute(draggedNode, 'highlighted');
        }
      },
      mousedown: (e) => {
        const mouseEvent = e.original;
        if (mouseEvent.buttons !== 0 && !sigma.getCustomBBox()) {
          sigma.setCustomBBox(sigma.getBBox());
        }
      }
    });
  }, [registerEvents, sigma, draggedNode]);

  return null;
};

// Компонент для сохранения ссылки на sigma
const SigmaRef = ({ sigmaRef }) => {
  const sigma = useSigma();

  useEffect(() => {
    if (sigma && sigmaRef) {
      sigmaRef.current = sigma;
    }
  }, [sigma, sigmaRef]);

  return null;
};

// Компонент для управления графом (как в LightRAG GraphControl)
const GraphControl = ({ onNodeClick, graph, selectedNode, focusedNode }) => {
  const sigma = useSigma();
  const registerEvents = useRegisterEvents();
  const setSettings = useSetSettings();
  const { assign: assignLayout } = useLayoutForceAtlas2({
    iterations: 300
  });

  // Устанавливаем граф в sigma и применяем layout
  useEffect(() => {
    if (graph && sigma) {
      try {
        if (typeof sigma.setGraph === 'function') {
          sigma.setGraph(graph);
        } else {
          sigma.graph = graph;
        }

        assignLayout();

        setTimeout(() => {
          try {
            const camera = sigma.getCamera();
            camera.animatedReset({ duration: 500 });
          } catch (error) {
            console.error('Error resetting camera:', error);
          }
        }, 1000);
      } catch (error) {
        console.error('Error setting graph on sigma instance:', error);
      }
    }
  }, [sigma, graph, assignLayout]);

  // Регистрируем события
  useEffect(() => {
    const events = {
      enterNode: () => {},
      leaveNode: () => {},
      clickNode: (event) => {
        const graph = sigma.getGraph();
        if (graph.hasNode(event.node) && onNodeClick) {
          onNodeClick(event.node);
        }
      },
      clickStage: () => {
        if (onNodeClick) {
          onNodeClick(null);
        }
      }
    };

    registerEvents(events);
  }, [registerEvents, sigma, onNodeClick]);

  // Настройка редукторов для узлов и рёбер
  useEffect(() => {
    if (!sigma) return;

    setSettings({
      nodeReducer: (node, data) => {
        const graph = sigma.getGraph();
        if (!graph.hasNode(node)) {
          return { ...data, highlighted: false };
        }

        const newData = { ...data, highlighted: data.highlighted || false };
        const _focusedNode = focusedNode || selectedNode;

        if (_focusedNode && graph.hasNode(_focusedNode)) {
          if (node === _focusedNode || graph.neighbors(_focusedNode).includes(node)) {
            newData.highlighted = true;
            if (node === selectedNode) {
              newData.borderColor = '#F57F17';
            }
          } else {
            newData.highlighted = false;
          }
        }

        newData.labelColor = '#FFFFFF';
        return newData;
      },
      edgeReducer: (edge, data) => {
        const graph = sigma.getGraph();
        if (!graph.hasEdge(edge)) {
          return { ...data, hidden: false };
        }

        const newData = { ...data, hidden: false, labelColor: '#FFFFFF' };
        const _focusedNode = focusedNode || selectedNode;

        if (_focusedNode && graph.hasNode(_focusedNode)) {
          if (graph.extremities(edge).includes(_focusedNode)) {
            newData.color = '#F57F17';
          } else {
            newData.color = data.color || '#666666';
          }
        } else {
          newData.color = data.color || '#666666';
        }

        return newData;
      }
    });
  }, [setSettings, sigma, selectedNode, focusedNode]);

  return null;
};

// Функция создания графа из сырых данных (как в LightRAG createSigmaGraph)
const createSigmaGraph = (rawData, typeColorMap = new Map()) => {
  if (!rawData || !rawData.nodes || rawData.nodes.length === 0) {
    return null;
  }

  const graph = new UndirectedGraph();
  const nodeIdMap = {};
  const nodeDegrees = {};

  rawData.nodes.forEach((node, index) => {
    if (!node.id) return;
    nodeIdMap[node.id] = index;
    nodeDegrees[node.id] = 0;
  });

  rawData.edges.forEach((edge) => {
    if (nodeIdMap[edge.source] !== undefined && nodeIdMap[edge.target] !== undefined) {
      nodeDegrees[edge.source] = (nodeDegrees[edge.source] || 0) + 1;
      nodeDegrees[edge.target] = (nodeDegrees[edge.target] || 0) + 1;
    }
  });

  let minDegree = Number.MAX_SAFE_INTEGER;
  let maxDegree = 0;

  Object.values(nodeDegrees).forEach(degree => {
    minDegree = Math.min(minDegree, degree);
    maxDegree = Math.max(maxDegree, degree);
  });

  const range = maxDegree - minDegree || 1;
  const scale = MAX_NODE_SIZE - MIN_NODE_SIZE;

  rawData.nodes.forEach((rawNode) => {
    if (!rawNode.id) return;

    const nodeId = rawNode.id;
    const entityType = rawNode.properties?.entity_type || rawNode.labels?.[0] || 'unknown';

    const { color, map: updatedMap } = resolveNodeColor(entityType, typeColorMap);
    if (updatedMap !== typeColorMap) {
      updatedMap.forEach((value, key) => {
        typeColorMap.set(key, value);
      });
    }

    const degree = nodeDegrees[nodeId] || 0;
    const nodeSize = range > 0
      ? Math.round(MIN_NODE_SIZE + scale * Math.pow((degree - minDegree) / range, 0.5))
      : MIN_NODE_SIZE;

    const x = Math.random();
    const y = Math.random();

    try {
      graph.addNode(nodeId, {
        label: rawNode.labels?.join(', ') || nodeId,
        color: color,
        x: x,
        y: y,
        size: nodeSize,
        borderColor: NODE_BORDER_COLOR,
        borderSize: NODE_BORDER_SIZE,
        entityType: entityType,
        properties: rawNode.properties || {}
      });
    } catch (error) {
      console.error('Error adding node:', nodeId, error);
    }
  });

  let minWeight = Number.MAX_SAFE_INTEGER;
  let maxWeight = 0;

  rawData.edges.forEach((edge) => {
    const weight = edge.properties?.weight !== undefined ? Number(edge.properties.weight) : 1;
    minWeight = Math.min(minWeight, weight);
    maxWeight = Math.max(maxWeight, weight);
  });

  const weightRange = maxWeight - minWeight || 1;
  const sizeScale = MAX_EDGE_SIZE - MIN_EDGE_SIZE;

  rawData.edges?.forEach((rawEdge) => {
    if (!rawEdge.source || !rawEdge.target) return;

    if (graph.hasNode(rawEdge.source) && graph.hasNode(rawEdge.target)) {
      const weight = rawEdge.properties?.weight !== undefined ? Number(rawEdge.properties.weight) : 1;
      const scaledSize = weightRange > 0
        ? MIN_EDGE_SIZE + sizeScale * Math.pow((weight - minWeight) / weightRange, 0.5)
        : MIN_EDGE_SIZE;

      try {
        graph.addEdge(rawEdge.source, rawEdge.target, {
          label: rawEdge.properties?.keywords || rawEdge.type || '',
          size: scaledSize,
          originalWeight: weight,
          type: 'curvedNoArrow',
          color: '#888888'
        });
      } catch (error) {
        // duplicate edge etc.
      }
    }
  });

  return graph;
};

// ========== Brand DNA labels ==========
const BRAND_DNA_LABELS = {
  summary: 'Резюме',
  tone: 'Тон',
  formality: 'Формальность',
  emotionality: 'Эмоциональность',
  vocabulary: 'Характерная лексика',
  sentence_style: 'Стиль предложений',
  hooks: 'Приёмы захвата внимания',
  cta_style: 'Призывы к действию',
  topics: 'Ключевые темы',
  audience: 'Целевая аудитория',
  unique_traits: 'Уникальные черты',
  example_fragments: 'Примеры стиля',
};

const STRING_FIELDS = new Set(['tone', 'formality', 'emotionality', 'sentence_style', 'cta_style', 'audience', 'summary']);
const LIST_FIELDS = new Set(['vocabulary', 'hooks', 'topics', 'unique_traits', 'example_fragments']);

// ========== Style of Voice Panel (Accordion) ==========
function StyleOfVoicePanel() {
  const [posts, setPosts] = useState('');
  const [name, setName] = useState('');
  const [brandVoices, setBrandVoices] = useState([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [loadingStored, setLoadingStored] = useState(true);
  const [error, setError] = useState(null);
  const [expandedId, setExpandedId] = useState(null);
  const [showForm, setShowForm] = useState(false);

  // Edit mode state
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState('');
  const [editDna, setEditDna] = useState({});
  const [saving, setSaving] = useState(false);

  // Load all brand voices on mount
  useEffect(() => {
    (async () => {
      try {
        const data = await brandVoiceAPI.getAll();
        setBrandVoices(data || []);
      } catch (err) {
        if (err.response?.status !== 401 && err.response?.status !== 404) {
          console.error('Failed to load brand voices:', err);
        }
      } finally {
        setLoadingStored(false);
      }
    })();
  }, []);

  const handleAnalyze = async () => {
    if (!posts.trim() || analyzing) return;
    setAnalyzing(true);
    setError(null);
    try {
      const data = await brandVoiceAPI.analyze(posts, name.trim() || undefined);
      setBrandVoices(prev => [data, ...prev]);
      setExpandedId(data.id);
      setPosts('');
      setName('');
      setShowForm(false);
    } catch (err) {
      const detail = err.response?.data?.detail || err.message;
      setError(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await brandVoiceAPI.delete(id);
      setBrandVoices(prev => prev.filter(bv => bv.id !== id));
      if (expandedId === id) setExpandedId(null);
      if (editingId === id) setEditingId(null);
    } catch (err) {
      console.error('Failed to delete brand voice:', err);
    }
  };

  // --- Edit mode handlers ---
  const startEdit = (bv) => {
    setEditingId(bv.id);
    setEditName(bv.name || '');
    setEditDna(JSON.parse(JSON.stringify(bv.brand_dna || {})));
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditName('');
    setEditDna({});
  };

  const handleEditStringField = (key, value) => {
    setEditDna(prev => ({ ...prev, [key]: value }));
  };

  const handleEditListItem = (key, index, value) => {
    setEditDna(prev => {
      const arr = [...(prev[key] || [])];
      arr[index] = value;
      return { ...prev, [key]: arr };
    });
  };

  const handleRemoveListItem = (key, index) => {
    setEditDna(prev => {
      const arr = [...(prev[key] || [])];
      arr.splice(index, 1);
      return { ...prev, [key]: arr };
    });
  };

  const handleAddListItem = (key) => {
    setEditDna(prev => {
      const arr = [...(prev[key] || []), ''];
      return { ...prev, [key]: arr };
    });
  };

  const handleSave = async (id) => {
    setSaving(true);
    try {
      // Clean empty strings from lists
      const cleanedDna = { ...editDna };
      for (const key of LIST_FIELDS) {
        if (Array.isArray(cleanedDna[key])) {
          cleanedDna[key] = cleanedDna[key].filter(v => v && v.trim());
        }
      }
      const updated = await brandVoiceAPI.update(id, {
        name: editName.trim() || undefined,
        brand_dna: cleanedDna,
      });
      setBrandVoices(prev => prev.map(bv => bv.id === id ? updated : bv));
      setEditingId(null);
    } catch (err) {
      console.error('Failed to update brand voice:', err);
    } finally {
      setSaving(false);
    }
  };

  const renderValue = (key, value) => {
    if (Array.isArray(value)) {
      if (key === 'example_fragments') {
        return (
          <div className="brand-dna-fragments">
            {value.map((item, i) => (
              <div key={i} className="brand-dna-fragment">{item}</div>
            ))}
          </div>
        );
      }
      return (
        <div className="brand-dna-tags">
          {value.map((item, i) => (
            <span key={i} className="brand-dna-tag">{item}</span>
          ))}
        </div>
      );
    }
    return <span className="brand-dna-value">{String(value)}</span>;
  };

  const renderEditField = (key) => {
    if (STRING_FIELDS.has(key)) {
      return (
        <textarea
          className="bv-edit-textarea"
          value={editDna[key] || ''}
          onChange={(e) => handleEditStringField(key, e.target.value)}
          rows={key === 'summary' ? 3 : 2}
        />
      );
    }
    if (LIST_FIELDS.has(key)) {
      const items = editDna[key] || [];
      return (
        <div className="bv-edit-list">
          {items.map((item, i) => (
            <div key={i} className="bv-edit-list-item">
              <input
                className="bv-edit-list-input"
                type="text"
                value={item}
                onChange={(e) => handleEditListItem(key, i, e.target.value)}
              />
              <button
                className="bv-edit-list-remove"
                onClick={() => handleRemoveListItem(key, i)}
                title="Удалить"
              >
                ×
              </button>
            </div>
          ))}
          <button
            className="bv-edit-list-add"
            onClick={() => handleAddListItem(key)}
          >
            + Добавить
          </button>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="style-voice-panel">
      <div className="bv-panel-top">
        <div>
          <h3 className="style-voice-title">Style of Voice</h3>
          <p className="style-voice-subtitle">Ваши стили голоса</p>
        </div>
        <button className="bv-add-btn" onClick={() => setShowForm(f => !f)}>
          {showForm ? '✕' : '+ Новый анализ'}
        </button>
      </div>

      {showForm && (
        <div className="bv-form">
          <input
            className="bv-name-input"
            type="text"
            placeholder="Название стиля"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <textarea
            className="style-voice-textarea"
            placeholder="Вставьте 5-10 ваших постов, разделяя их пустой строкой..."
            value={posts}
            onChange={(e) => setPosts(e.target.value)}
            rows={6}
          />
          <button
            className="style-voice-analyze-btn"
            onClick={handleAnalyze}
            disabled={!posts.trim() || analyzing}
          >
            {analyzing ? (
              <>
                <span className="btn-spinner" />
                Анализирую...
              </>
            ) : 'Анализировать'}
          </button>
          {error && (
            <div className="style-voice-error">{error}</div>
          )}
        </div>
      )}

      {loadingStored && brandVoices.length === 0 && (
        <div className="style-voice-loading">Загрузка сохранённых стилей...</div>
      )}

      {/* Accordion list */}
      {brandVoices.length > 0 && (
        <div className="bv-accordion">
          {brandVoices.map((bv) => {
            const isExpanded = expandedId === bv.id;
            const isEditing = editingId === bv.id;
            const dna = bv.brand_dna || {};
            const tone = dna.tone || '';
            const audience = dna.audience || '';
            const metaParts = [tone, audience].filter(Boolean);
            return (
              <div key={bv.id} className={`bv-item ${isExpanded ? 'bv-item-expanded' : ''}`}>
                <div
                  className="bv-item-header"
                  onClick={() => { if (!isEditing) setExpandedId(isExpanded ? null : bv.id); }}
                >
                  <div className="bv-item-info">
                    {isEditing ? (
                      <input
                        className="bv-edit-name-input"
                        type="text"
                        value={editName}
                        onChange={(e) => setEditName(e.target.value)}
                        onClick={(e) => e.stopPropagation()}
                      />
                    ) : (
                      <span className="bv-item-name">{bv.name || 'Мой стиль'}</span>
                    )}
                    {!isExpanded && !isEditing && metaParts.length > 0 && (
                      <span className="bv-item-meta">{metaParts.join(' · ')}</span>
                    )}
                  </div>
                  <div className="bv-item-actions">
                    {isExpanded && !isEditing && (
                      <button
                        className="bv-edit-btn"
                        onClick={(e) => { e.stopPropagation(); startEdit(bv); }}
                        title="Редактировать"
                      >
                        ✎
                      </button>
                    )}
                    <button
                      className="bv-delete-btn"
                      onClick={(e) => { e.stopPropagation(); handleDelete(bv.id); }}
                      title="Удалить"
                    >
                      ✕
                    </button>
                    <span className={`bv-chevron ${isExpanded ? 'bv-chevron-open' : ''}`}>▾</span>
                  </div>
                </div>
                {isExpanded && !isEditing && dna && (
                  <div className="bv-item-body">
                    {Object.entries(BRAND_DNA_LABELS).map(([key, label]) => {
                      const value = dna[key];
                      if (value === undefined || value === null) return null;
                      if (Array.isArray(value) && value.length === 0) return null;
                      return (
                        <div key={key} className="brand-dna-field">
                          <span className="brand-dna-label">{label}</span>
                          {renderValue(key, value)}
                        </div>
                      );
                    })}
                  </div>
                )}
                {isExpanded && isEditing && (
                  <div className="bv-item-body bv-edit-body">
                    {Object.entries(BRAND_DNA_LABELS).map(([key, label]) => (
                      <div key={key} className="brand-dna-field">
                        <span className="brand-dna-label">{label}</span>
                        {renderEditField(key)}
                      </div>
                    ))}
                    <div className="bv-edit-actions">
                      <button
                        className="bv-save-btn"
                        onClick={() => handleSave(bv.id)}
                        disabled={saving}
                      >
                        {saving ? 'Сохранение...' : 'Сохранить'}
                      </button>
                      <button
                        className="bv-cancel-btn"
                        onClick={cancelEdit}
                        disabled={saving}
                      >
                        Отмена
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

// ========== Main Component ==========
function KnowledgeBase() {
  const navigate = useNavigate();
  const [graph, setGraph] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [focusedNode, setFocusedNode] = useState(null);
  const [showDocsPanel, setShowDocsPanel] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [showLegend, setShowLegend] = useState(false);
  const [typeColorMap, setTypeColorMap] = useState(new Map());
  const sigmaRef = useRef(null);

  useEffect(() => {
    loadGraph();
  }, []);

  const loadGraph = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await graphAPI.getFullGraph('*', 3, 1000);

      if (!data || !data.nodes || data.nodes.length === 0) {
        setGraph(null);
        return;
      }

      const newGraph = createSigmaGraph(data, typeColorMap);

      if (newGraph && newGraph.order > 0) {
        setGraph(newGraph);
        if (typeColorMap.size > 0) {
          setTypeColorMap(new Map(typeColorMap));
        }
      } else {
        setGraph(null);
      }
    } catch (error) {
      console.error('Error loading graph:', error);
      if (error.response?.status === 503 || error.response?.data?.detail?.includes('LightRAG server is not available')) {
        setError('LightRAG сервер недоступен. Убедитесь, что сервис запущен на порту 9621.');
      } else if (error.response?.status === 401) {
        setGraph(null);
        setError(null);
      } else {
        const errorMsg = error.response?.data?.detail || error.message;
        const errorText = Array.isArray(errorMsg) ? errorMsg.map(e => e.msg || e).join(', ') : String(errorMsg);
        setError('Ошибка загрузки графа: ' + errorText);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleNodeClick = useCallback((nodeId) => {
    if (!graph) {
      setSelectedNode(null);
      return;
    }

    if (!nodeId) {
      setSelectedNode(null);
      graph.forEachNode((n) => {
        graph.setNodeAttribute(n, 'highlighted', false);
      });
      return;
    }

    const node = graph.getNodeAttributes(nodeId);
    setSelectedNode({ id: nodeId, ...node });

    graph.forEachNode((n) => {
      graph.setNodeAttribute(n, 'highlighted', false);
    });

    graph.setNodeAttribute(nodeId, 'highlighted', true);
    graph.neighbors(nodeId).forEach((neighbor) => {
      graph.setNodeAttribute(neighbor, 'highlighted', true);
    });
  }, [graph]);

  const filteredNodes = useMemo(() => {
    if (!graph || !searchQuery.trim()) return [];
    const query = searchQuery.toLowerCase();
    const results = [];
    graph.forEachNode((nodeId) => {
      const node = graph.getNodeAttributes(nodeId);
      if (
        node.label?.toLowerCase().includes(query) ||
        node.entityType?.toLowerCase().includes(query) ||
        node.properties?.description?.toLowerCase().includes(query)
      ) {
        results.push({ id: nodeId, ...node });
      }
    });
    return results.slice(0, 10);
  }, [graph, searchQuery]);

  const nodeTypes = useMemo(() => {
    if (!graph) return [];
    const types = new Set();
    graph.forEachNode((nodeId) => {
      const node = graph.getNodeAttributes(nodeId);
      const type = node.entityType || 'Entity';
      types.add(type);
    });
    return Array.from(types).sort();
  }, [graph]);

  const typeColorMapForDisplay = useMemo(() => {
    const map = {};
    if (graph) {
      graph.forEachNode((nodeId) => {
        const node = graph.getNodeAttributes(nodeId);
        const type = node.entityType || 'unknown';
        const { color } = resolveNodeColor(type, typeColorMap);
        map[type] = color;
      });
    }
    return map;
  }, [graph, typeColorMap]);

  const focusOnNode = useCallback((nodeId) => {
    if (sigmaRef.current && graph?.hasNode(nodeId)) {
      const node = graph.getNodeAttributes(nodeId);
      const camera = sigmaRef.current.getCamera();
      camera.animate({
        x: node.x,
        y: node.y,
        ratio: 0.5,
      }, {
        duration: 1000,
      });
      handleNodeClick(nodeId);
    }
  }, [graph, handleNodeClick]);

  const resetView = () => {
    if (sigmaRef.current) {
      const camera = sigmaRef.current.getCamera();
      camera.animatedReset({ duration: 500 });
    }
    setSelectedNode(null);
    if (graph) {
      graph.forEachNode((node) => {
        graph.removeNodeAttribute(node, 'highlighted');
      });
    }
  };

  const sigmaSettings = useMemo(() => ({
    allowInvalidContainer: true,
    defaultNodeType: 'default',
    defaultEdgeType: 'curvedNoArrow',
    renderEdgeLabels: false,
    minCameraRatio: 0.05,
    maxCameraRatio: 20,
    defaultNodeColor: '#4A90E2',
    defaultEdgeColor: '#888888',
    backgroundColor: 'transparent',
    edgeProgramClasses: {
      arrow: EdgeArrowProgram,
      curvedArrow: EdgeCurvedArrowProgram,
      curvedNoArrow: createEdgeCurveProgram(),
    },
    nodeProgramClasses: {
      default: NodeBorderProgram,
      circle: NodeCircleProgram,
      point: NodePointProgram,
    },
    labelGridCellSize: 60,
    labelRenderedSizeThreshold: 12,
    enableEdgeEvents: true,
    labelColor: { color: '#FFFFFF', attribute: 'labelColor' },
    edgeLabelColor: { color: '#FFFFFF', attribute: 'labelColor' },
    labelSize: 12,
  }), []);

  // ---- Render helpers ----
  const renderGraphHeader = () => (
    <div className="graph-header">
      <button className="workspace-back-btn" onClick={() => navigate('/expert-workspace')}>
        ← Рабочий стол
      </button>
      <h2>База знаний</h2>
    </div>
  );

  // ---- Loading state ----
  if (loading) {
    return (
      <div className="knowledge-graph">
        <div className="knowledge-base-layout">
          <div className="knowledge-base-left">
            {renderGraphHeader()}
            <div className="graph-container">
              <div className="loading">Загрузка графа...</div>
            </div>
          </div>
          <div className="knowledge-base-right">
            <StyleOfVoicePanel />
          </div>
        </div>
      </div>
    );
  }

  // ---- Error state ----
  if (error) {
    return (
      <div className="knowledge-graph">
        <div className="knowledge-base-layout">
          <div className="knowledge-base-left">
            {renderGraphHeader()}
            <div className="graph-container">
              <div className="error-message">{error}</div>
            </div>
          </div>
          <div className="knowledge-base-right">
            <StyleOfVoicePanel />
          </div>
        </div>
      </div>
    );
  }

  // ---- Empty graph ----
  if (!graph || graph.order === 0) {
    return (
      <div className="knowledge-graph">
        <div className="knowledge-base-layout">
          <div className="knowledge-base-left">
            {renderGraphHeader()}
            <div className="graph-container empty-graph-container">
              <div className="empty-graph-message">
                <div className="empty-graph-icon">🕸️</div>
                <h3>Граф знаний пуст</h3>
                <p>Загрузите документы, чтобы построить ваш персональный граф знаний</p>
                <button
                  className="upload-button"
                  style={{ marginTop: '20px' }}
                  onClick={() => setShowDocsPanel(true)}
                >
                  📄 Загрузить документы
                </button>
              </div>
            </div>
          </div>
          <div className="knowledge-base-right">
            <StyleOfVoicePanel />
          </div>
        </div>

        {showDocsPanel && (
          <>
            <div className="kb-panel-overlay open" onClick={() => setShowDocsPanel(false)} />
            <div className="kb-docs-panel open">
              <div className="kb-panel-header">
                <h2>Документы</h2>
                <button className="kb-panel-close" onClick={() => setShowDocsPanel(false)}>✕</button>
              </div>
              <div className="kb-panel-body">
                <DocumentsManager />
              </div>
            </div>
          </>
        )}
      </div>
    );
  }

  // ---- Normal graph view ----
  return (
    <div className="knowledge-graph">
      <div className="knowledge-base-layout">
        <div className="knowledge-base-left">
          {renderGraphHeader()}

          <div className="graph-container">
            <SigmaContainer
              settings={sigmaSettings}
              className="sigma-container"
            >
              <SigmaRef sigmaRef={sigmaRef} />
              <GraphControl
                onNodeClick={handleNodeClick}
                graph={graph}
                selectedNode={selectedNode?.id}
                focusedNode={focusedNode}
              />
              <GraphEvents />
            </SigmaContainer>

            {/* Search */}
            <div className="graph-controls">
              <input
                type="text"
                placeholder="Поиск по узлам..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="search-input"
              />
              {searchQuery && filteredNodes.length > 0 && (
                <div className="search-results">
                  {filteredNodes.map((node) => (
                    <div
                      key={node.id}
                      className="search-result-item"
                      onClick={() => {
                        focusOnNode(node.id);
                        setSearchQuery('');
                      }}
                    >
                      <div
                        className="result-color"
                        style={{ backgroundColor: typeColorMapForDisplay[node.entityType] || DEFAULT_NODE_COLOR }}
                      />
                      <span>{node.label}</span>
                      <span className="result-type">{node.entityType}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Toolbar */}
            <div className="graph-toolbar">
              <button className="toolbar-btn" onClick={() => setShowDocsPanel(true)} title="Документы">&#128196;</button>
              <button className="toolbar-btn" onClick={loadGraph} disabled={loading} title="Обновить граф">
                {loading ? '…' : '↻'}
              </button>
              {graph && graph.order > 0 && (
                <button className="toolbar-btn" onClick={resetView} title="Сбросить вид">⌂</button>
              )}
              <button className={`toolbar-btn ${showLegend ? 'toolbar-btn-active' : ''}`}
                onClick={() => setShowLegend(!showLegend)} title="Легенда">&#9678;</button>
            </div>

            {/* Legend */}
            {showLegend && nodeTypes.length > 0 && (
              <div className="graph-legend">
                <h4>Легенда</h4>
                <div className="legend-items">
                  {nodeTypes.map(type => (
                    <div key={type} className="legend-item">
                      <div
                        className="legend-color"
                        style={{ backgroundColor: typeColorMapForDisplay[type] || DEFAULT_NODE_COLOR }}
                      />
                      <span>{type}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Stats */}
            <div className="graph-stats">
              <span>Узлов: {graph.order}</span>
              <span>Связей: {graph.size}</span>
            </div>

            {selectedNode && (
              <div className="node-info">
                <div className="node-info-header">
                  <h3>{selectedNode.label}</h3>
                  <button
                    onClick={() => handleNodeClick(null)}
                    className="close-button"
                  >
                    ✕
                  </button>
                </div>
                <div className="node-info-content">
                  <p><strong>Тип:</strong> {selectedNode.entityType}</p>
                  {selectedNode.properties?.description && (
                    <p className="node-description">
                      <strong>Описание:</strong> {selectedNode.properties.description}
                    </p>
                  )}
                  {selectedNode.properties && Object.keys(selectedNode.properties).length > 0 && (
                    <div className="properties">
                      <strong>Свойства:</strong>
                      <ul>
                        {Object.entries(selectedNode.properties)
                          .filter(([key]) => key !== 'description')
                          .slice(0, 10)
                          .map(([key, value]) => (
                            <li key={key}>
                              <strong>{key}:</strong> {String(value)}
                            </li>
                          ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
        <div className="knowledge-base-right">
          <StyleOfVoicePanel />
        </div>
      </div>

      {showDocsPanel && (
        <>
          <div className="kb-panel-overlay open" onClick={() => setShowDocsPanel(false)} />
          <div className="kb-docs-panel open">
            <div className="kb-panel-header">
              <h2>Документы</h2>
              <button className="kb-panel-close" onClick={() => setShowDocsPanel(false)}>✕</button>
            </div>
            <div className="kb-panel-body">
              <DocumentsManager />
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default KnowledgeBase;
