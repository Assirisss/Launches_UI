import axiosInstance from './axiosInstance';

const AUTH_URL = '/api/v1';

// Auth API
export const authAPI = {
  // Register new user
  async register(username, email, password, acceptedTerms = false) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/register`, {
      username,
      email,
      password,
      accepted_terms: acceptedTerms
    });
    return response.data;
  },

  // Login with email and password
  async login(email, password) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/login`, {
      email,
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
  },

  // Refresh user data from server and update localStorage
  async refreshUser() {
    const response = await axiosInstance.get(`${AUTH_URL}/auth/me`);
    const userData = response.data;
    localStorage.setItem('user', JSON.stringify(userData));
    return userData;
  },

  // Verify email with code
  async verifyEmail(userId, code) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/verify-email`, {
      user_id: userId,
      code: code
    });
    return response.data;
  },

  // Resend verification code
  async resendVerificationCode(userId) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/resend-verification`, null, {
      params: { user_id: userId }
    });
    return response.data;
  },

  // Get verification status
  async getVerificationStatus(userId) {
    const response = await axiosInstance.get(`${AUTH_URL}/auth/verification-status/${userId}`);
    return response.data;
  },

  // Change password
  async changePassword(oldPassword, newPassword) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/change-password`, {
      old_password: oldPassword,
      new_password: newPassword
    });
    return response.data;
  },

  // Request password reset code
  async forgotPassword(email) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/forgot-password`, {
      email
    });
    return response.data;
  },

  // Verify password reset code
  async verifyResetCode(userId, code) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/verify-reset-code`, {
      user_id: userId,
      code: code
    });
    return response.data;
  },

  // Reset password with code
  async resetPassword(userId, code, newPassword) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/reset-password`, {
      user_id: userId,
      code: code,
      new_password: newPassword
    });
    return response.data;
  },

  // Resend password reset code
  async resendResetCode(userId) {
    const response = await axiosInstance.post(`${AUTH_URL}/auth/resend-reset-code`, null, {
      params: { user_id: userId }
    });
    return response.data;
  },

  // Get password reset status
  async getResetStatus(userId) {
    const response = await axiosInstance.get(`${AUTH_URL}/auth/reset-status/${userId}`);
    return response.data;
  }
};
