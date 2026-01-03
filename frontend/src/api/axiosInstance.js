import axios from 'axios';
import { authAPI } from './auth';

// Create axios instance with proper configuration
// In production (when served from FastAPI), use relative URLs
// In development (when served from Vite dev server), use relative URLs (proxy will handle it)
const axiosInstance = axios.create({
  baseURL: '', // Use relative URLs - works in both dev (via proxy) and production
  headers: {
    'Content-Type': 'application/json',
  },
});

// Setup interceptors for this instance
// Request interceptor - add token to all requests
axiosInstance.interceptors.request.use(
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
axiosInstance.interceptors.response.use(
  (response) => {
    return response;
  },
  (error) => {
    if (error.response && error.response.status === 401) {
      // Check if this is a LightRAG endpoint - don't redirect for LightRAG
      // LightRAG can work in guest mode, so 401 from LightRAG is not a critical error
      const requestUrl = error.config?.url || '';
      const baseURL = error.config?.baseURL || '';
      const fullUrl = baseURL + requestUrl;
      
      // Check multiple patterns to catch LightRAG endpoints
      const isLightRAGEndpoint = 
        requestUrl.includes('/api/v1/lightrag') || 
        requestUrl.includes('/lightrag') ||
        requestUrl.includes('lightrag') ||
        fullUrl.includes('/api/v1/lightrag') ||
        fullUrl.includes('/lightrag') ||
        fullUrl.includes('lightrag');
      
      if (import.meta.env.DEV) {
        console.log('401 error detected:', {
          requestUrl,
          baseURL,
          fullUrl,
          isLightRAGEndpoint,
          currentPath: window.location.pathname
        });
      }
      
      if (!isLightRAGEndpoint) {
        // For non-LightRAG endpoints, redirect to login
        if (import.meta.env.DEV) {
          console.log('Non-LightRAG 401, redirecting to login');
        }
        authAPI.logout();
        // Redirect to login page
        if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
          window.location.href = '/login';
        }
      } else {
        // For LightRAG endpoints, don't redirect - just log and let component handle it
        if (import.meta.env.DEV) {
          console.log('LightRAG endpoint 401 error, NOT redirecting to login - allowing guest mode');
        }
      }
      // Always reject the error so component can handle it
    }
    return Promise.reject(error);
  }
);

export default axiosInstance;

