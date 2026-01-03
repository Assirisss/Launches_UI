import axios from 'axios';
import { authAPI } from './auth';

// Setup axios interceptors for authentication
export function setupAxiosInterceptors() {
  // Request interceptor - add token to all requests
  axios.interceptors.request.use(
    (config) => {
      const token = authAPI.getToken();
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    },
    (error) => {
      return Promise.reject(error);
    }
  );

  // Response interceptor - handle 401 errors
  axios.interceptors.response.use(
    (response) => {
      return response;
    },
    (error) => {
      if (error.response && error.response.status === 401) {
        // Check if this is a LightRAG endpoint - don't redirect for LightRAG
        const requestUrl = error.config?.url || '';
        const isLightRAGEndpoint = requestUrl.includes('/api/v1/lightrag') || 
                                    requestUrl.includes('/lightrag') ||
                                    requestUrl.includes('lightrag');
        
        if (!isLightRAGEndpoint) {
          // Unauthorized - clear token and redirect to login (only for non-LightRAG endpoints)
          authAPI.logout();
          // Redirect to login page
          if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
            window.location.href = '/login';
          }
        } else {
          // For LightRAG endpoints, don't redirect
          if (import.meta.env.DEV) {
            console.log('axiosSetup: LightRAG 401, not redirecting');
          }
        }
      }
      return Promise.reject(error);
    }
  );
}
