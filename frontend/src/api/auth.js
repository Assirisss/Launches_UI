import axiosInstance from './axiosInstance';

const AUTH_URL = '/api/v1';

// Auth API
export const authAPI = {
  // Register new user
  async register(username, email, password) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/register`, {
      username,
      email,
      password
    });
    return response.data;
  },

  // Login with username and password
  async login(username, password) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/login`, {
      username,
      password
    });
    return response.data;
  },

  // Get current user info
  async getCurrentUser() {
    const response = await axiosInstance.get(`${AUTH_URL}/auth/me`);
    return response.data;
  },

  // Get all users
  async getUsers() {
    const response = await axiosInstance.get(`${AUTH_URL}/users`);
    return response.data;
  },

  // Logout (clear local storage)
  logout() {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('user');
  },

  // Check if user is logged in
  isAuthenticated() {
    return !!localStorage.getItem('auth_token');
  },

  // Get stored token
  getToken() {
    return localStorage.getItem('auth_token');
  },

  // Get stored user
  getUser() {
    const user = localStorage.getItem('user');
    return user ? JSON.parse(user) : null;
  }
};
