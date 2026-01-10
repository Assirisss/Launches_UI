import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1';

/**
 * Folders API
 */
export const foldersAPI = {
  /**
   * Get all folders for current user
   * @returns {Promise<Array>}
   */
  async getFolders() {
    const response = await axiosInstance.get(`${API_PREFIX}/folders`);
    return response.data;
  },

  /**
   * Create a new folder
   * @param {string} name - Folder name
   * @param {string} [color] - Optional folder color
   * @returns {Promise<Object>}
   */
  async createFolder(name, color = null) {
    const response = await axiosInstance.post(`${API_PREFIX}/folders`, {
      name,
      color
    });
    return response.data;
  },

  /**
   * Update a folder
   * @param {string} folderId - Folder ID
   * @param {Object} data - Update data
   * @returns {Promise<Object>}
   */
  async updateFolder(folderId, data) {
    const response = await axiosInstance.put(`${API_PREFIX}/folders/${folderId}`, data);
    return response.data;
  },

  /**
   * Delete a folder
   * @param {string} folderId - Folder ID
   * @returns {Promise<void>}
   */
  async deleteFolder(folderId) {
    await axiosInstance.delete(`${API_PREFIX}/folders/${folderId}`);
  },

  /**
   * Move expert to folder or remove from folder
   * @param {string} expertId - Expert ID
   * @param {string|null} folderId - Folder ID (null to remove from folder)
   * @returns {Promise<Object>}
   */
  async moveExpertToFolder(expertId, folderId) {
    const response = await axiosInstance.put(`${API_PREFIX}/experts/${expertId}/folder`, {
      folder_id: folderId
    });
    return response.data;
  }
};
