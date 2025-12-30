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
}
