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
  assignAdminRole,
  assignProRole,
  changeUserRole,
};

export default adminAPI;
