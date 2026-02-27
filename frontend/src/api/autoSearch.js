import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1/auto-search';

/**
 * Auto-Search API for scanning Telegram channels
 */
const autoSearchAPI = {
  // --- Folder CRUD ---

  /**
   * Create a new folder
   * @param {string} name - Folder name
   * @param {string|null} color - Folder color (hex or name)
   * @returns {Promise<Object>} Folder object
   */
  async createFolder(name, color = null) {
    const response = await axiosInstance.post(`${API_PREFIX}/folders`, { name, color });
    return response.data;
  },

  /**
   * List all folders with channel counts
   * @returns {Promise<Array>} Array of folder objects
   */
  async listFolders() {
    const response = await axiosInstance.get(`${API_PREFIX}/folders`);
    return response.data;
  },

  /**
   * Update a folder
   * @param {string} folderId - Folder ID
   * @param {Object} data - Fields to update (name, color, position)
   * @returns {Promise<Object>} Updated folder object
   */
  async updateFolder(folderId, data) {
    const response = await axiosInstance.put(`${API_PREFIX}/folders/${folderId}`, data);
    return response.data;
  },

  /**
   * Delete a folder and all its channels
   * @param {string} folderId - Folder ID
   * @returns {Promise<Object>} Success message
   */
  async deleteFolder(folderId) {
    const response = await axiosInstance.delete(`${API_PREFIX}/folders/${folderId}`);
    return response.data;
  },

  // --- Channel operations ---

  /**
   * Get list of channels for current user
   * @param {string|null} folderId - Filter by folder ID (null = all channels)
   * @returns {Promise<{channels: Array, total: number}>}
   */
  async listChannels(folderId = null) {
    const params = {};
    if (folderId) {
      params.folder_id = folderId;
    }
    const response = await axiosInstance.get(`${API_PREFIX}/channels`, { params });
    return response.data;
  },

  /**
   * Add a channel to the user's list
   * @param {string} channel - Channel username or URL
   * @param {string|null} folderId - Folder ID to add the channel to
   * @returns {Promise<Object>} Channel object
   */
  async addChannel(channel, folderId = null) {
    const payload = { channel };
    if (folderId) {
      payload.folder_id = folderId;
    }
    const response = await axiosInstance.post(`${API_PREFIX}/channels`, payload);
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
  async scan(limit = 20, minSubscribers = null, maxSubscribers = null) {
    const payload = { limit };
    if (minSubscribers !== null && minSubscribers !== undefined) {
      payload.min_subscribers = minSubscribers;
    }
    if (maxSubscribers !== null && maxSubscribers !== undefined && maxSubscribers > 0) {
      payload.max_subscribers = maxSubscribers;
    }
    const response = await axiosInstance.post(`${API_PREFIX}/scan`, payload);
    return response.data;
  },

  /**
   * Start a new background scan with WebSocket progress updates
   * @param {Object} options - Scan options
   * @param {number} [options.limit=20] - Maximum number of new channels to find
   * @param {number} [options.min_subscribers=null] - Minimum subscribers filter
   * @param {string|null} [options.folder_id=null] - Scan only channels in this folder
   * @returns {Promise<{task_id: string, websocket_url: string, channels_to_scan: number}>}
   */
  async startScan({ limit = 20, min_subscribers = null, max_subscribers = null, folder_id = null }) {
    const payload = { limit };

    if (min_subscribers !== null && min_subscribers !== undefined) {
      payload.min_subscribers = min_subscribers;
    }

    if (max_subscribers !== null && max_subscribers !== undefined && max_subscribers > 0) {
      payload.max_subscribers = max_subscribers;
    }

    if (folder_id) {
      payload.folder_id = folder_id;
    }

    const response = await axiosInstance.post(`${API_PREFIX}/scan/start`, payload);
    return response.data; // {task_id, websocket_url, channels_to_scan}
  }
};

export default autoSearchAPI;
