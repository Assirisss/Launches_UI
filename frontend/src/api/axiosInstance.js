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
      // Unauthorized - clear token and redirect to login
      authAPI.logout();
      // Redirect to login page
      if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export default axiosInstance;

