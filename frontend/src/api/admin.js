/**
 * Admin API client for system-wide configuration
 */
import axiosInstance from './axiosInstance';

const BASE_URL = '/api/v1/admin';

/**
 * Get all system prompt configurations
 * Admin only
 * @returns {Promise<Object>} All system prompts keyed by block_name
 */
export async function getAllSystemPrompts() {
  const response = await axiosInstance.get(`${BASE_URL}/prompts`);
  return response.data.prompts;
}

/**
 * Get system prompt configuration for a specific block
 * Admin only
 * @param {string} blockName - Block name ('offer', 'post_writer', 'objection_handler')
 * @returns {Promise<Object>} Prompt configuration
 */
export async function getSystemPrompt(blockName) {
  const response = await axiosInstance.get(`${BASE_URL}/prompts/${blockName}`);
  return response.data.data;
}

/**
 * Save system prompt configuration for a block
 * Admin only
 * @param {string} blockName - Block name ('offer', 'post_writer', 'objection_handler')
 * @param {Object} promptData - Prompt configuration data
 * @returns {Promise<Object>} Response with message
 */
export async function saveSystemPrompt(blockName, promptData) {
  const response = await axiosInstance.put(`${BASE_URL}/prompts/${blockName}`, {
    data: promptData
  });
  return response.data;
}

/**
 * Delete system prompt configuration for a block
 * Admin only
 * @param {string} blockName - Block name to delete
 * @returns {Promise<Object>} Response with message
 */
export async function deleteSystemPrompt(blockName) {
  const response = await axiosInstance.delete(`${BASE_URL}/prompts/${blockName}`);
  return response.data;
}

/**
 * Upload a system material that will be visible to all users
 * Admin only
 * @param {File} file - File to upload
 * @returns {Promise<Object>} Response with created material
 */
export async function uploadSystemMaterial(file) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await axiosInstance.post(`${BASE_URL}/materials`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
}

/**
 * Get all system materials
 * Admin only
 * @returns {Promise<Array>} List of all system materials
 */
export async function getSystemMaterials() {
  const response = await axiosInstance.get(`${BASE_URL}/materials`);
  return response.data.materials;
}

/**
 * Delete a system material
 * Admin only
 * @param {string} materialId - ID of the material to delete
 * @returns {Promise<Object>} Response with message
 */
export async function deleteSystemMaterial(materialId) {
  const response = await axiosInstance.delete(`${BASE_URL}/materials/${materialId}`);
  return response.data;
}

/**
 * Assign admin role to a user by email (super admin only)
 * @param {string} email - Email of user to promote to admin
 * @returns {Promise<Object>} Response with message and updated user
 */
export async function assignAdminRole(email) {
  const response = await axiosInstance.post(`${BASE_URL}/assign-admin`, {
    email: email
  });
  return response.data;
}

/**
 * Assign pro role to a user by email (admin or super admin)
 * @param {string} email - Email of user to promote to pro
 * @returns {Promise<Object>} Response with message and updated user
 */
export async function assignProRole(email) {
  const response = await axiosInstance.post(`${BASE_URL}/assign-pro`, {
    email: email
  });
  return response.data;
}

/**
 * Change user role (super admin only)
 * @param {string} email - Email of user whose role to change
 * @param {string} role - New role ('admin', 'pro', or 'user')
 * @returns {Promise<Object>} Response with message and updated user
 */
export async function changeUserRole(email, role) {
  const response = await axiosInstance.post(`${BASE_URL}/change-role`, {
    email: email,
    role: role
  });
  return response.data;
}

export const adminAPI = {
  getAllSystemPrompts,
  getSystemPrompt,
  saveSystemPrompt,
  deleteSystemPrompt,
  uploadSystemMaterial,
  getSystemMaterials,
  deleteSystemMaterial,
  assignAdminRole,
  assignProRole,
  changeUserRole,
};

export default adminAPI;
