/**
 * API client for materials
 */
import axiosInstance from './axiosInstance';

const API_BASE = '/api/v1/materials';

/**
 * Get list of all materials for current user
 * @returns {Promise<Array>} List of materials
 */
export const getMaterials = async () => {
  const response = await axiosInstance.get(API_BASE);
  return response.data;
};

/**
 * Get a specific material by ID
 * @param {string} materialId - Material ID
 * @returns {Promise<Object>} Material data
 */
export const getMaterial = async (materialId) => {
  const response = await axiosInstance.get(`${API_BASE}/${materialId}`);
  return response.data;
};

/**
 * Upload a new material file
 * @param {File} file - File to upload
 * @param {string} name - Optional material name
 * @param {Function} onUploadProgress - Optional upload progress callback
 * @returns {Promise<Object>} Created material data
 */
export const uploadMaterial = async (file, name = null, onUploadProgress = null) => {
  const formData = new FormData();
  formData.append('file', file);
  if (name) {
    formData.append('name', name);
  }

  const response = await axiosInstance.post(`${API_BASE}/upload`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 300000, // 5 minutes for large files
    onUploadProgress: onUploadProgress
      ? (progressEvent) => {
          if (progressEvent.total) {
            const percentCompleted = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            onUploadProgress(percentCompleted);
          }
        }
      : undefined
  });

  return response.data;
};

/**
 * Download a material file
 * @param {string} materialId - Material ID
 * @returns {Promise<Blob>} File blob
 */
export const downloadMaterial = async (materialId) => {
  const response = await axiosInstance.get(`${API_BASE}/${materialId}/download`, {
    responseType: 'blob'
  });
  return response.data;
};

/**
 * Delete a material
 * @param {string} materialId - Material ID
 * @returns {Promise<void>}
 */
export const deleteMaterial = async (materialId) => {
  await axiosInstance.delete(`${API_BASE}/${materialId}`);
};

/**
 * Move material to folder or remove from folder
 * @param {string} materialId - Material ID
 * @param {string|null} folderId - Folder ID (null to remove from folder)
 * @returns {Promise<Object>}
 */
export const moveMaterialToFolder = async (materialId, folderId) => {
  const response = await axiosInstance.put(`${API_BASE}/${materialId}/folder`, {
    folder_id: folderId
  });
  return response.data;
};

