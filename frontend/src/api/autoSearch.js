import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1/auto-search';

/**
 * Auto-Search API for scanning Telegram channels
 */
const autoSearchAPI = {
  /**
   * Get list of channels for current user
   * @returns {Promise<{channels: Array, total: number}>}
   */
  async listChannels() {
    const response = await axiosInstance.get(`${API_PREFIX}/channels`);
    return response.data;
  },

  /**
   * Add a channel to the user's list
   * @param {string} channel - Channel username or URL
   * @returns {Promise<Object>} Channel object
   */
  async addChannel(channel) {
    const response = await axiosInstance.post(`${API_PREFIX}/channels`, {
      channel
    });
    return response.data;
  },

  /**
   * Delete a channel from the user's list
   * @param {string} channelId - Channel ID
   * @returns {Promise<Object>} Success message
   */
  async deleteChannel(channelId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/channels/${channelId}`);
    return response.data;
  },

  /**
   * Scan Telegram channels and find similar channels
   * Uses channels from database as seeds
   * @param {number} [limit=20] - Maximum number of channels to return
   * @param {number} [minSubscribers=null] - Minimum number of subscribers filter
   * @returns {Promise<{channels: Array, total_scanned: number, message: string}>}
   */
  async scan(limit = 20, minSubscribers = null) {
    const payload = { limit };
    if (minSubscribers !== null && minSubscribers !== undefined) {
      payload.min_subscribers = minSubscribers;
    }
    const response = await axiosInstance.post(`${API_PREFIX}/scan`, payload);
    return response.data;
  },

  /**
   * Start a new background scan with WebSocket progress updates
   * @param {Object} options - Scan options
   * @param {number} [options.limit=20] - Maximum number of new channels to find
   * @param {number} [options.min_subscribers=null] - Minimum subscribers filter
   * @returns {Promise<{task_id: string, websocket_url: string, channels_to_scan: number}>}
   */
  async startScan({ limit = 20, min_subscribers = null }) {
    const payload = { limit };

    if (min_subscribers !== null && min_subscribers !== undefined) {
      payload.min_subscribers = min_subscribers;
    }

    const response = await axiosInstance.post(`${API_PREFIX}/scan/start`, payload);
    return response.data; // {task_id, websocket_url, channels_to_scan}
  }
};

export default autoSearchAPI;
