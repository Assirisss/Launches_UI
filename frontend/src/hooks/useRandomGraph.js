import Graph from 'graphology';

/**
 * Hook for generating random graphs (for development/testing)
 */
export default function useRandomGraph() {
  const randomGraph = () => {
    const graph = new Graph();
    
    // Generate a small random graph for testing
    const nodeCount = 10;
    const edgeCount = 15;
    
    // Add nodes
    for (let i = 0; i < nodeCount; i++) {
      graph.addNode(String(i), {
        label: `Node ${i}`,
        size: 10,
        color: '#7b2cbf',
        x: Math.random() * 1000,
        y: Math.random() * 1000,
      });
    }
    
    // Add edges
    for (let i = 0; i < edgeCount; i++) {
      const source = String(Math.floor(Math.random() * nodeCount));
      const target = String(Math.floor(Math.random() * nodeCount));
      if (source !== target && !graph.hasEdge(source, target)) {
        graph.addEdge(source, target, {
          label: 'relation',
          size: 2,
          color: '#2a2a3a',
          type: 'curvedNoArrow',
        });
      }
    }
    
    return graph;
  };

  return { randomGraph };
}

export const NodeType = {};
export const EdgeType = {};

