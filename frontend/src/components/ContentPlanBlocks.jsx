import React, { useCallback, useMemo, useRef, useEffect } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  useNodesState,
  useEdgesState,
  addEdge,
  Handle,
  Position,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import './ContentPlan.css';

const NODE_WIDTH = 300;
const NODE_HEIGHT = 150;
const VERTICAL_SPACING = 200;

// Custom node component
function PostNode({ data }) {
  return (
    <div className="post-node">
      {/* Handle for connecting from this node (source) */}
      <Handle
        type="source"
        position={Position.Bottom}
        style={{ background: '#6a6a6a', width: 10, height: 10 }}
      />
      {/* Handle for connecting to this node (target) */}
      <Handle
        type="target"
        position={Position.Top}
        style={{ background: '#6a6a6a', width: 10, height: 10 }}
      />
      <div className="post-node-header">
        <h4 className="post-node-title">{data.title}</h4>
        <div className="post-node-actions">
          <button
            className="post-node-delete"
            onClick={(e) => {
              e.stopPropagation(); // Prevent node click when clicking delete
              data.onDelete && data.onDelete(data.post.id);
            }}
            title="Удалить"
          >
            🗑️
          </button>
        </div>
      </div>
      <div className="post-node-content">
        <p className="post-node-text">{data.text}</p>
      </div>
      <div className="post-node-footer">
        <span className="post-node-date">
          📅 {new Date(data.publish_date).toLocaleDateString('ru-RU')}
        </span>
      </div>
    </div>
  );
}

const nodeTypes = {
  post: PostNode,
};

function ContentPlanBlocks({ posts, onEdit, onDelete, onUpdatePost }) {
  // Use refs to store stable references to callbacks
  const onEditRef = useRef(onEdit);
  const onDeleteRef = useRef(onDelete);
  const onUpdatePostRef = useRef(onUpdatePost);
  const postsRef = useRef(posts);

  // Load saved positions from localStorage
  const loadSavedPositions = useCallback(() => {
    try {
      const saved = localStorage.getItem('contentPlanBlockPositions');
      return saved ? JSON.parse(saved) : {};
    } catch (error) {
      console.error('Error loading saved positions:', error);
      return {};
    }
  }, []);

  // Save positions to localStorage
  const savePositions = useCallback((nodes) => {
    try {
      const positions = {};
      nodes.forEach(node => {
        positions[node.id] = node.position;
      });
      localStorage.setItem('contentPlanBlockPositions', JSON.stringify(positions));
    } catch (error) {
      console.error('Error saving positions:', error);
    }
  }, []);

  // Load saved viewport from localStorage
  const loadSavedViewport = useCallback(() => {
    try {
      const saved = localStorage.getItem('contentPlanBlockViewport');
      return saved ? JSON.parse(saved) : { x: 0, y: 0, zoom: 1 };
    } catch (error) {
      console.error('Error loading saved viewport:', error);
      return { x: 0, y: 0, zoom: 1 };
    }
  }, []);

  // Save viewport to localStorage
  const saveViewport = useCallback((viewport) => {
    try {
      localStorage.setItem('contentPlanBlockViewport', JSON.stringify(viewport));
    } catch (error) {
      console.error('Error saving viewport:', error);
    }
  }, []);

  // Update refs when props change
  useEffect(() => {
    onEditRef.current = onEdit;
    onDeleteRef.current = onDelete;
    onUpdatePostRef.current = onUpdatePost;
    postsRef.current = posts;
  }, [onEdit, onDelete, onUpdatePost, posts]);

  // Create initial nodes and edges from posts (only used for initial state)
  const { initialNodes, initialEdges } = useMemo(() => {
    if (!posts || posts.length === 0) {
      return { initialNodes: [], initialEdges: [] };
    }

    // Load saved positions
    const savedPositions = loadSavedPositions();

    const nodes = posts.map((post, index) => ({
      id: post.id,
      type: 'post',
      position: savedPositions[post.id] || { x: 100, y: index * VERTICAL_SPACING + 50 },
      data: {
        title: post.title,
        text: post.text.length > 100 ? post.text.substring(0, 100) + '...' : post.text,
        publish_date: post.publish_date,
        post: post,
        onEdit: onEditRef.current,
        onDelete: onDeleteRef.current,
      },
    }));

    const edges = [];

    // Create edges based on parent_post_id relationships only
    posts.forEach((post) => {
      if (post.parent_post_id) {
        edges.push({
          id: `e${post.parent_post_id}-${post.id}`,
          source: post.parent_post_id,
          target: post.id,
          type: 'smoothstep',
          animated: true,
          label: 'продолжение',
          style: { stroke: '#6a6a6a', strokeWidth: 2 },
          deletable: true,
        });
      }
    });

    return { initialNodes: nodes, initialEdges: edges };
  }, [posts, loadSavedPositions]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  // Store nodes ref for position preservation
  const nodesRef = useRef(nodes);
  useEffect(() => {
    nodesRef.current = nodes;
  }, [nodes]);

  // Custom nodes change handler that saves positions
  const handleNodesChange = useCallback((changes) => {
    onNodesChange(changes);
    
    // Save positions after node position changes
    const hasPositionChange = changes.some(change => 
      change.type === 'position' && change.dragging === false
    );
    
    if (hasPositionChange) {
      // Use setTimeout to ensure state has updated
      setTimeout(() => {
        savePositions(nodesRef.current);
      }, 0);
    }
  }, [onNodesChange, savePositions]);

  // Handle viewport changes (zoom and pan)
  const handleMove = useCallback((event, viewport) => {
    saveViewport(viewport);
  }, [saveViewport]);

  // Handle node click for editing
  const onNodeClick = useCallback(
    (event, node) => {
      // Find the post data
      const post = postsRef.current.find(p => p.id === node.id);
      if (post && onEditRef.current) {
        onEditRef.current(post);
      }
    },
    []
  );

  // Handle edge deletion
  const handleEdgesChange = useCallback(
    (changes) => {
      onEdgesChange(changes);

      // Check if any edges were removed
      changes.forEach((change) => {
        if (change.type === 'remove' && change.id) {
          // Find the edge that was removed
          const currentEdges = edges;
          const removedEdge = currentEdges.find(e => e.id === change.id);
          if (removedEdge && onUpdatePostRef.current) {
            // Find the target post and remove its parent_post_id
            const targetPost = postsRef.current.find(p => p.id === removedEdge.target);
            if (targetPost && targetPost.parent_post_id) {
              const updateData = {
                title: targetPost.title,
                text: targetPost.text,
                publish_date: targetPost.publish_date,
                parent_post_id: null // Remove parent connection
              };
              onUpdatePostRef.current(removedEdge.target, updateData);
            }
          }
        }
      });
    },
    [onEdgesChange, edges]
  );

  const onConnect = useCallback(
    async (params) => {
      // Prevent self-connection
      if (params.source === params.target) {
        return;
      }

      // Check if connection already exists
      const currentEdges = edges;
      const existingEdge = currentEdges.find(
        e => e.source === params.source && e.target === params.target
      );
      if (existingEdge) {
        return; // Don't create duplicate connections
      }

      // Add edge to UI immediately
      setEdges((eds) => addEdge({
        ...params,
        id: `e${params.source}-${params.target}`,
        type: 'smoothstep',
        animated: true,
        label: 'продолжение',
        style: { stroke: '#6a6a6a', strokeWidth: 2 },
        deletable: true,
      }, eds));

      // Update the target post's parent_post_id via API
      if (onUpdatePostRef.current && params.target) {
        const targetPost = postsRef.current.find(p => p.id === params.target);
        if (targetPost) {
          // Get current post data
          const updateData = {
            title: targetPost.title,
            text: targetPost.text,
            publish_date: targetPost.publish_date,
            parent_post_id: params.source // Set parent to source post
          };
          try {
            await onUpdatePostRef.current(params.target, updateData);
          } catch (error) {
            // If update fails, remove the edge we just added
            setEdges((eds) => eds.filter(e => e.id !== `e${params.source}-${params.target}`));
          }
        }
      }
    },
    [setEdges, edges]
  );

  // Update nodes and edges when posts change - use ref to preserve positions
  useEffect(() => {
    // Only update if posts actually changed (not just reference)
    const currentPosts = postsRef.current;
    if (!currentPosts || currentPosts.length === 0) {
      // Only clear if we had posts before (to avoid flickering)
      if (nodes.length > 0 || edges.length > 0) {
        setNodes([]);
        setEdges([]);
      }
      return;
    }

    // Create a map of existing node positions
    const existingPositions = new Map();
    nodesRef.current.forEach(node => {
      existingPositions.set(node.id, node.position);
    });

    // Load saved positions from localStorage
    const savedPositions = loadSavedPositions();

    // Create new nodes, preserving positions where possible
    const newNodes = currentPosts.map((post, index) => {
      // Priority: existing position > saved position > default position
      const existingPosition = existingPositions.get(post.id);
      const savedPosition = savedPositions[post.id];
      const position = existingPosition || savedPosition || { x: 100, y: index * VERTICAL_SPACING + 50 };

      return {
        id: post.id,
        type: 'post',
        position,
        data: {
          title: post.title,
          text: post.text.length > 100 ? post.text.substring(0, 100) + '...' : post.text,
          publish_date: post.publish_date,
          post: post,
          onEdit: onEditRef.current,
          onDelete: onDeleteRef.current,
        },
      };
    });

    // Create new edges based on parent_post_id relationships
    const newEdges = [];
    currentPosts.forEach((post) => {
      if (post.parent_post_id) {
        // Verify that both source and target posts exist
        const sourceExists = currentPosts.some(p => p.id === post.parent_post_id);
        const targetExists = currentPosts.some(p => p.id === post.id);
        if (sourceExists && targetExists) {
          newEdges.push({
            id: `e${post.parent_post_id}-${post.id}`,
            source: post.parent_post_id,
            target: post.id,
            type: 'smoothstep',
            animated: true,
            label: 'продолжение',
            style: { stroke: '#6a6a6a', strokeWidth: 2 },
            deletable: true,
          });
        }
      }
    });

    // Only update if there are actual changes to avoid unnecessary re-renders
    const nodesChanged = JSON.stringify(nodes.map(n => ({ id: n.id, position: n.position }))) !== 
                         JSON.stringify(newNodes.map(n => ({ id: n.id, position: n.position })));
    const edgesChanged = JSON.stringify(edges.map(e => ({ id: e.id, source: e.source, target: e.target }))) !== 
                         JSON.stringify(newEdges.map(e => ({ id: e.id, source: e.source, target: e.target })));

    if (nodesChanged || edgesChanged) {
      setNodes(newNodes);
      setEdges(newEdges);
    }
  }, [posts, setNodes, setEdges, nodes, edges, loadSavedPositions]);

  if (posts.length === 0) {
    return (
      <div className="content-plan-empty">
        <p>Нет постов. Добавьте первый пост, чтобы начать работу с контент-планом.</p>
      </div>
    );
  }

  const savedViewport = loadSavedViewport();

  return (
    <div className="content-plan-blocks">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={handleNodesChange}
        onEdgesChange={handleEdgesChange}
        onConnect={onConnect}
        onNodeClick={onNodeClick}
        onMoveEnd={handleMove}
        nodeTypes={nodeTypes}
        minZoom={0.1}
        maxZoom={2}
        nodesDraggable={true}
        nodesConnectable={true}
        defaultViewport={savedViewport}
      >
        <Background />
        <Controls />
      </ReactFlow>
    </div>
  );
}

export default ContentPlanBlocks;

