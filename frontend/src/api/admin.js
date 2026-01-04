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

export const adminAPI = {
  getAllSystemPrompts,
  getSystemPrompt,
  saveSystemPrompt,
  deleteSystemPrompt,
};

export default adminAPI;
