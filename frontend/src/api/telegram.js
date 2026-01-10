import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1/telegram';

/**
 * Telegram authentication API
 */
export const telegramAPI = {
  /**
   * Get current Telegram authorization status
   * @returns {Promise<{authorized: boolean, username?: string, first_name?: string, last_name?: string}>}
   */
  async getAuthStatus() {
    const response = await axiosInstance.get(`${API_PREFIX}/auth/status`);
    return response.data;
  },

  /**
   * Send verification code to phone number
   * @param {string} phone - Phone number with country code (e.g., +79991234567)
   * @returns {Promise<{message: string, phone: string}>}
   */
  async sendCode(phone) {
    const response = await axiosInstance.post(`${API_PREFIX}/auth/send-code`, {
      phone
    });
    return response.data;
  },

  /**
   * Verify code and complete authorization
   * @param {string} phone - Phone number
   * @param {string} code - Verification code from Telegram
   * @param {string} [password] - 2FA password if required
   * @returns {Promise<{message: string, username: string, first_name: string, last_name: string}>}
   */
  async verifyCode(phone, code, password = null) {
    const response = await axiosInstance.post(`${API_PREFIX}/auth/verify-code`, {
      phone,
      code,
      password: password || undefined
    });
    return response.data;
  },

  /**
   * Logout from Telegram
   * @returns {Promise<{message: string}>}
   */
  async logout() {
    const response = await axiosInstance.post(`${API_PREFIX}/auth/logout`);
    return response.data;
  }
};
