import React, { useCallback, useMemo } from 'react';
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
  // Create nodes and edges from posts
  const { initialNodes, initialEdges } = useMemo(() => {
    if (!posts || posts.length === 0) {
      return { initialNodes: [], initialEdges: [] };
    }

    const nodes = posts.map((post, index) => ({
      id: post.id,
      type: 'post',
      position: { x: 100, y: index * VERTICAL_SPACING + 50 },
      data: {
        title: post.title,
        text: post.text.length > 100 ? post.text.substring(0, 100) + '...' : post.text,
        publish_date: post.publish_date,
        post: post,
        onEdit,
        onDelete,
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
        });
      }
    });

    return { initialNodes: nodes, initialEdges: edges };
  }, [posts, onEdit, onDelete, onUpdatePost]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  // Handle node click for editing
  const onNodeClick = useCallback(
    (event, node) => {
      // Find the post data
      const post = posts.find(p => p.id === node.id);
      if (post && onEdit) {
        onEdit(post);
      }
    },
    [posts, onEdit]
  );

  // Handle edge deletion
  const handleEdgesChange = useCallback(
    (changes) => {
      onEdgesChange(changes);
      
      // Check if any edges were removed
      changes.forEach((change) => {
        if (change.type === 'remove' && change.id) {
          // Find the edge that was removed
          const removedEdge = edges.find(e => e.id === change.id);
          if (removedEdge && onUpdatePost) {
            // Find the target post and remove its parent_post_id
            const targetPost = posts.find(p => p.id === removedEdge.target);
            if (targetPost && targetPost.parent_post_id) {
              const updateData = {
                title: targetPost.title,
                text: targetPost.text,
                publish_date: targetPost.publish_date,
                parent_post_id: null // Remove parent connection
              };
              onUpdatePost(removedEdge.target, updateData);
            }
          }
        }
      });
    },
    [onEdgesChange, edges, posts, onUpdatePost]
  );

  const onConnect = useCallback(
    async (params) => {
      // Prevent self-connection
      if (params.source === params.target) {
        return;
      }

      // Check if connection already exists
      const existingEdge = edges.find(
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
      }, eds));
      
      // Update the target post's parent_post_id via API
      if (onUpdatePost && params.target) {
        const targetPost = posts.find(p => p.id === params.target);
        if (targetPost) {
          // Get current post data
          const updateData = {
            title: targetPost.title,
            text: targetPost.text,
            publish_date: targetPost.publish_date,
            parent_post_id: params.source // Set parent to source post
          };
          try {
            await onUpdatePost(params.target, updateData);
          } catch (error) {
            // If update fails, remove the edge we just added
            setEdges((eds) => eds.filter(e => e.id !== `e${params.source}-${params.target}`));
          }
        }
      }
    },
    [setEdges, onUpdatePost, posts, edges]
  );

  // Update nodes when posts change - use ref to preserve positions
  const nodesRef = React.useRef(nodes);
  React.useEffect(() => {
    nodesRef.current = nodes;
  }, [nodes]);

  React.useEffect(() => {
    if (!posts || posts.length === 0) {
      setNodes([]);
      setEdges([]);
      return;
    }

    const newNodes = posts.map((post, index) => {
      // Try to preserve existing position if node exists
      const existingNode = nodesRef.current.find(n => n.id === post.id);
      const position = existingNode?.position || { x: 100, y: index * VERTICAL_SPACING + 50 };
      
      return {
        id: post.id,
        type: 'post',
        position,
        data: {
          title: post.title,
          text: post.text.length > 100 ? post.text.substring(0, 100) + '...' : post.text,
          publish_date: post.publish_date,
          post: post,
          onEdit,
          onDelete,
        },
      };
    });

    const newEdges = [];
    
    // Create edges based on parent_post_id relationships only
    posts.forEach((post) => {
      if (post.parent_post_id) {
        newEdges.push({
          id: `e${post.parent_post_id}-${post.id}`,
          source: post.parent_post_id,
          target: post.id,
          type: 'smoothstep',
          animated: true,
          label: 'продолжение',
          style: { stroke: '#6a6a6a', strokeWidth: 2 },
        });
      }
    });

    setNodes(newNodes);
    setEdges(newEdges);
  }, [posts, onEdit, onDelete, setNodes, setEdges]);

  if (posts.length === 0) {
    return (
      <div className="content-plan-empty">
        <p>Нет постов. Добавьте первый пост, чтобы начать работу с контент-планом.</p>
      </div>
    );
  }

  return (
    <div className="content-plan-blocks">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={handleEdgesChange}
        onConnect={onConnect}
        onNodeClick={onNodeClick}
        nodeTypes={nodeTypes}
        fitView
        minZoom={0.1}
        maxZoom={2}
        nodesDraggable={true}
        nodesConnectable={true}
        edgesDeletable={true}
        elementsSelectable={true}
      >
        <Background />
        <Controls />
      </ReactFlow>
    </div>
  );
}

export default ContentPlanBlocks;


