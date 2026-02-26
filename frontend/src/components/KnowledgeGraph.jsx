import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { SigmaContainer, useRegisterEvents, useSigma, useSetSettings } from '@react-sigma/core';
import { useLayoutForceAtlas2 } from '@react-sigma/layout-forceatlas2';
import { EdgeArrowProgram, NodePointProgram, NodeCircleProgram } from 'sigma/rendering';
import { NodeBorderProgram } from '@sigma/node-border';
import { EdgeCurvedArrowProgram, createEdgeCurveProgram } from '@sigma/edge-curve';
import { UndirectedGraph } from 'graphology';
import { graphAPI } from '../api/lightrag';
import { resolveNodeColor, DEFAULT_NODE_COLOR } from '../utils/graphColor';
import DocumentsManager from './DocumentsManager';
import './KnowledgeGraph.css';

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
      console.log('SigmaRef: Sigma instance saved to ref');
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

  // Устанавливаем граф в sigma и применяем layout (как в LightRAG)
  useEffect(() => {
    if (graph && sigma) {
      console.log('GraphControl: Setting graph to sigma, order =', graph.order, ', size =', graph.size);
      try {
        if (typeof sigma.setGraph === 'function') {
          sigma.setGraph(graph);
          console.log('GraphControl: Graph set via setGraph()');
        } else {
          sigma.graph = graph;
          console.log('GraphControl: Graph set via direct assignment');
        }
        
        // Применяем layout
        assignLayout();
        console.log('GraphControl: Layout assigned');
        
        // Сбрасываем камеру
        setTimeout(() => {
          try {
            const camera = sigma.getCamera();
            camera.animatedReset({ duration: 500 });
            console.log('GraphControl: Camera reset');
          } catch (error) {
            console.error('Error resetting camera:', error);
          }
        }, 1000);
      } catch (error) {
        console.error('Error setting graph on sigma instance:', error);
      }
    } else {
      if (!graph) console.log('GraphControl: No graph available');
      if (!sigma) console.log('GraphControl: No sigma instance available');
    }
  }, [sigma, graph, assignLayout]);

  // Регистрируем события (как в LightRAG)
  useEffect(() => {
    const events = {
      enterNode: (event) => {
        if (!event.event.original.buttons) {
          const graph = sigma.getGraph();
          if (graph.hasNode(event.node)) {
            // Можно добавить focusedNode state если нужно
          }
        }
      },
      leaveNode: () => {
        // Можно очистить focusedNode
      },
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

  // Настройка редукторов для узлов и рёбер (как в LightRAG)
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

        // Если есть выбранный/фокусированный узел, подсвечиваем его и соседей
        if (_focusedNode && graph.hasNode(_focusedNode)) {
          if (node === _focusedNode || graph.neighbors(_focusedNode).includes(node)) {
            newData.highlighted = true;
            if (node === selectedNode) {
              newData.borderColor = '#F57F17';
            }
          } else {
            // Не подсвечиваем, но НЕ меняем цвет - оставляем оригинальный
            newData.highlighted = false;
          }
        }

        // Для темной темы используем белые метки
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

        // Если есть выбранный узел, подсвечиваем связанные рёбра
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
    console.log('createSigmaGraph: No data or empty nodes');
    return null;
  }

  console.log('createSigmaGraph: Creating graph with', rawData.nodes.length, 'nodes and', rawData.edges?.length || 0, 'edges');

  const graph = new UndirectedGraph();
  const nodeIdMap = {};
  const nodeDegrees = {};

  // Инициализируем степени узлов
  rawData.nodes.forEach((node, index) => {
    if (!node.id) {
      console.warn('Node without id at index', index, node);
      return;
    }
    nodeIdMap[node.id] = index;
    nodeDegrees[node.id] = 0;
  });

  // Вычисляем степени узлов
  rawData.edges.forEach((edge) => {
    if (nodeIdMap[edge.source] !== undefined && nodeIdMap[edge.target] !== undefined) {
      nodeDegrees[edge.source] = (nodeDegrees[edge.source] || 0) + 1;
      nodeDegrees[edge.target] = (nodeDegrees[edge.target] || 0) + 1;
    }
  });

  // Вычисляем размеры узлов на основе степеней (как в LightRAG)
  let minDegree = Number.MAX_SAFE_INTEGER;
  let maxDegree = 0;

  Object.values(nodeDegrees).forEach(degree => {
    minDegree = Math.min(minDegree, degree);
    maxDegree = Math.max(maxDegree, degree);
  });

  const range = maxDegree - minDegree || 1;
  const scale = MAX_NODE_SIZE - MIN_NODE_SIZE;

  // Добавляем узлы в граф (как в LightRAG)
  rawData.nodes.forEach((rawNode) => {
    if (!rawNode.id) {
      console.warn('Skipping node without id:', rawNode);
      return;
    }
    
    const nodeId = rawNode.id;
    const entityType = rawNode.properties?.entity_type || rawNode.labels?.[0] || 'unknown';
    
    // Получаем цвет узла (как в LightRAG)
    const { color, map: updatedMap } = resolveNodeColor(entityType, typeColorMap);
    if (updatedMap !== typeColorMap) {
      // Обновляем typeColorMap
      updatedMap.forEach((value, key) => {
        typeColorMap.set(key, value);
      });
    }

    // Вычисляем размер узла
    const degree = nodeDegrees[nodeId] || 0;
    const nodeSize = range > 0 
      ? Math.round(MIN_NODE_SIZE + scale * Math.pow((degree - minDegree) / range, 0.5))
      : MIN_NODE_SIZE;

    // Случайные координаты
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
  
  console.log('Added', graph.order, 'nodes to graph');

  // Вычисляем веса рёбер для масштабирования
  let minWeight = Number.MAX_SAFE_INTEGER;
  let maxWeight = 0;

  rawData.edges.forEach((edge) => {
    const weight = edge.properties?.weight !== undefined ? Number(edge.properties.weight) : 1;
    minWeight = Math.min(minWeight, weight);
    maxWeight = Math.max(maxWeight, weight);
  });

  const weightRange = maxWeight - minWeight || 1;
  const sizeScale = MAX_EDGE_SIZE - MIN_EDGE_SIZE;

  // Добавляем рёбра в граф (как в LightRAG)
  let edgesAdded = 0;
  rawData.edges?.forEach((rawEdge) => {
    if (!rawEdge.source || !rawEdge.target) {
      console.warn('Edge missing source or target:', rawEdge);
      return;
    }
    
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
        edgesAdded++;
      } catch (error) {
        console.warn('Error adding edge:', rawEdge.source, '->', rawEdge.target, error);
      }
    } else {
      console.warn('Edge references missing nodes:', rawEdge.source, rawEdge.target);
    }
  });

  console.log('Added', edgesAdded, 'edges to graph');
  console.log('Final graph: order =', graph.order, ', size =', graph.size);

  return graph;
};

function KnowledgeGraph() {
  const [graph, setGraph] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [focusedNode, setFocusedNode] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [showLegend, setShowLegend] = useState(true);
  const [showDocsPanel, setShowDocsPanel] = useState(false);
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
      
      console.log('Graph data received:', data);
      console.log('Nodes count:', data?.nodes?.length);
      console.log('Edges count:', data?.edges?.length);
      
      if (!data || !data.nodes || data.nodes.length === 0) {
        console.log('No graph data available');
        setGraph(null);
        return;
      }
      
      // Создаём граф используя функцию из LightRAG
      const newGraph = createSigmaGraph(data, typeColorMap);
      
      console.log('Graph created:', newGraph);
      console.log('Graph order (nodes):', newGraph?.order);
      console.log('Graph size (edges):', newGraph?.size);
      
      if (newGraph && newGraph.order > 0) {
        setGraph(newGraph);
        // Обновляем typeColorMap если он изменился
        if (typeColorMap.size > 0) {
          setTypeColorMap(new Map(typeColorMap));
        }
      } else {
        console.warn('Graph is empty or invalid');
        setGraph(null);
      }
      
    } catch (error) {
      console.error('Error loading graph:', error);
      // Проверяем, если это ошибка недоступности сервиса
      if (error.response?.status === 503 || error.response?.data?.detail?.includes('LightRAG server is not available')) {
        setError('LightRAG сервер недоступен. Убедитесь, что сервис запущен на порту 9621. Для запуска используйте: docker compose up или lightrag-server');
      } else if (error.response?.status === 401) {
        // Для ошибок аутентификации (401) показываем пустой граф вместо ошибки
        // Это позволяет новым пользователям видеть пустой граф, который они могут заполнить
        console.log('Authentication error, showing empty graph for new user');
        setGraph(null);
        setError(null); // Не показываем ошибку, показываем пустой граф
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
      // Снимаем подсветку со всех узлов
      graph.forEachNode((n) => {
        graph.setNodeAttribute(n, 'highlighted', false);
      });
      return;
    }
    
    const node = graph.getNodeAttributes(nodeId);
    setSelectedNode({ id: nodeId, ...node });
    
    // Подсвечиваем выбранный узел и его соседей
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

  // Получаем цвета для типов узлов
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

  const focusOnNode = (nodeId) => {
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
  };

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

  if (loading) {
    return (
      <div className="knowledge-graph">
        <div className="loading">Загрузка графа...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="knowledge-graph">
        <div className="error-message">⚠️ {error}</div>
      </div>
    );
  }

  // Для пустого графа показываем интерфейс с возможностью загрузки документов
  if (!graph || graph.order === 0) {
    return (
      <div className="knowledge-graph">
        <div className="graph-header">
          <h2>Граф знаний</h2>
        </div>

        <div className="graph-container empty-graph-container">
          <div className="graph-toolbar">
            <button className="toolbar-btn" onClick={loadGraph} title="Обновить">&#8635;</button>
            <button className="toolbar-btn" onClick={() => setShowDocsPanel(true)} title="Документы">&#9776;</button>
          </div>
          <div className="empty-graph-message">
            <div className="empty-graph-icon">&#128376;&#65039;</div>
            <h3>Граф знаний пуст</h3>
            <p>Загрузите документы, чтобы построить ваш персональный граф знаний</p>
          </div>
        </div>

        {showDocsPanel && (
          <>
            <div className="kb-panel-overlay open" onClick={() => setShowDocsPanel(false)} />
            <div className="kb-docs-panel open">
              <div className="kb-panel-header">
                <h2>Документы</h2>
                <button className="kb-panel-close" onClick={() => setShowDocsPanel(false)}>&#10005;</button>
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

  return (
    <div className="knowledge-graph">
      <div className="graph-header">
        <h2>Граф знаний</h2>
      </div>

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

        <div className="graph-controls">
          <div className="search-box">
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
        </div>

        <div className="graph-toolbar">
          <button className="toolbar-btn" onClick={loadGraph} title="Обновить">&#8635;</button>
          <button className="toolbar-btn" onClick={resetView} title="Сбросить вид">&#8962;</button>
          <button className={`toolbar-btn ${showLegend ? 'toolbar-btn-active' : ''}`}
            onClick={() => setShowLegend(!showLegend)} title="Легенда">&#9678;</button>
          <button className="toolbar-btn" onClick={() => setShowDocsPanel(true)} title="Документы">&#9776;</button>
        </div>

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

        {selectedNode && (
          <div className="node-info">
            <div className="node-info-header">
              <h3>{selectedNode.label}</h3>
              <button
                onClick={() => handleNodeClick(null)}
                className="close-button"
              >
                &#10005;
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

        <div className="graph-stats">
          <span>Узлов: {graph.order}</span>
          <span>Связей: {graph.size}</span>
        </div>
      </div>

      {showDocsPanel && (
        <>
          <div className="kb-panel-overlay open" onClick={() => setShowDocsPanel(false)} />
          <div className="kb-docs-panel open">
            <div className="kb-panel-header">
              <h2>Документы</h2>
              <button className="kb-panel-close" onClick={() => setShowDocsPanel(false)}>&#10005;</button>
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

export default KnowledgeGraph;
