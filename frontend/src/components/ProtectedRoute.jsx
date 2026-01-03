import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { authAPI } from '../api/auth';

function ProtectedRoute({ children }) {
  const location = useLocation();
  const isAuthenticated = authAPI.isAuthenticated();

  // Allow access to graph/knowledge graph routes without authentication
  // LightRAG can work in guest mode
  // Also allow /tools because it contains KnowledgeGraph
  const isGraphRoute = location.pathname.includes('/graph') || 
                       location.pathname.includes('/lightrag') ||
                       location.pathname.startsWith('/tools');

  // Debug logging
  if (import.meta.env.DEV) {
    console.log('ProtectedRoute check:', {
      pathname: location.pathname,
      isAuthenticated,
      isGraphRoute,
      willRedirect: !isAuthenticated && !isGraphRoute
    });
  }

  if (!isAuthenticated && !isGraphRoute) {
    // Redirect to login if not authenticated (except for graph routes)
    if (import.meta.env.DEV) {
      console.log('Redirecting to login from ProtectedRoute');
    }
    return <Navigate to="/login" replace />;
  }

  return children;
}

export default ProtectedRoute;
