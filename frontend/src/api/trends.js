import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1/trends';
const API_BASE_URL = import.meta.env.VITE_API_URL || '';

/**
 * Trends API for monitoring Telegram channel posts
 */
const trendsAPI = {
  // --- Topics ---

  async listTopics() {
    const response = await axiosInstance.get(`${API_PREFIX}/topics`);
    return response.data;
  },

  async addTopic(keyword) {
    const response = await axiosInstance.post(`${API_PREFIX}/topics`, { keyword });
    return response.data;
  },

  async deleteTopic(topicId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/topics/${topicId}`);
    return response.data;
  },

  // --- Channels ---

  async listChannels() {
    const response = await axiosInstance.get(`${API_PREFIX}/channels`);
    return response.data;
  },

  async addChannel(channel) {
    const response = await axiosInstance.post(`${API_PREFIX}/channels`, { channel });
    return response.data;
  },

  async deleteChannel(channelId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/channels/${channelId}`);
    return response.data;
  },

  // --- Posts ---

  async listPosts({ topic = null, channelId = null, offset = 0, limit = 30 } = {}) {
    const params = new URLSearchParams();
    if (topic) params.append('topic', topic);
    if (channelId) params.append('channel_id', channelId);
    params.append('offset', offset);
    params.append('limit', limit);
    const response = await axiosInstance.get(`${API_PREFIX}/posts?${params.toString()}`);
    return response.data;
  },

  async getPost(postId) {
    const response = await axiosInstance.get(`${API_PREFIX}/posts/${postId}`);
    return response.data;
  },

  async deletePost(postId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/posts/${postId}`);
    return response.data;
  },

  async clearAllPosts() {
    const response = await axiosInstance.delete(`${API_PREFIX}/posts`);
    return response.data;
  },

  // --- Refresh & Status ---

  async refresh() {
    const response = await axiosInstance.post(`${API_PREFIX}/refresh`);
    return response.data;
  },

  async getStatus() {
    const response = await axiosInstance.get(`${API_PREFIX}/status`);
    return response.data;
  },

  /**
   * Get full media URL for a trend post image
   * @param {string} path - Relative media path from post.media_urls
   * @returns {string} Full URL
   */
  getMediaUrl(path) {
    // media_urls already contain the full API path like /api/v1/trends/media/...
    if (path.startsWith('/api/')) {
      return `${API_BASE_URL}${path}`;
    }
    return `${API_BASE_URL}${API_PREFIX}/media/${path}`;
  }
};

export default trendsAPI;
