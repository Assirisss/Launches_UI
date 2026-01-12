/**
 * Telegram Bot API client
 */
import axiosInstance from './axiosInstance';

const BASE_URL = '/api/v1/telegram-bot';

/**
 * Create bot with questions
 * Admin only
 * @param {Object} botData - Bot data with name, token, and questions
 * @returns {Promise<Object>} Created bot
 */
export async function createBot(botData) {
  const response = await axiosInstance.post(BASE_URL, botData);
  return response.data;
}

/**
 * Get current bot configuration
 * Admin only
 * @returns {Promise<Object>} Bot configuration with questions
 */
export async function getBot() {
  const response = await axiosInstance.get(BASE_URL);
  return response.data;
}

/**
 * Update bot configuration
 * Admin only (bot must be stopped)
 * @param {Object} botData - Updated bot data
 * @returns {Promise<Object>} Updated bot
 */
export async function updateBot(botData) {
  const response = await axiosInstance.put(BASE_URL, botData);
  return response.data;
}

/**
 * Delete bot configuration
 * Admin only (bot must be stopped)
 * @returns {Promise<Object>} Response with message
 */
export async function deleteBot() {
  const response = await axiosInstance.delete(BASE_URL);
  return response.data;
}

/**
 * Start bot Docker container
 * Admin only
 * @returns {Promise<Object>} Status with container_id
 */
export async function startBot() {
  const response = await axiosInstance.post(`${BASE_URL}/start`);
  return response.data;
}

/**
 * Stop bot Docker container
 * Admin only
 * @returns {Promise<Object>} Status with stopped_at
 */
export async function stopBot() {
  const response = await axiosInstance.post(`${BASE_URL}/stop`);
  return response.data;
}

/**
 * Get bot status
 * Admin only
 * @returns {Promise<Object>} Bot status with container info
 */
export async function getBotStatus() {
  const response = await axiosInstance.get(`${BASE_URL}/status`);
  return response.data;
}

/**
 * Add new question to bot
 * Admin only (bot must be stopped)
 * @param {Object} question - Question data with text, order, and options
 * @returns {Promise<Object>} Created question
 */
export async function addQuestion(question) {
  const response = await axiosInstance.post(`${BASE_URL}/questions`, question);
  return response.data;
}

/**
 * Update question
 * Admin only (bot must be stopped)
 * @param {string} questionId - Question ID
 * @param {Object} question - Updated question data
 * @returns {Promise<Object>} Updated question
 */
export async function updateQuestion(questionId, question) {
  const response = await axiosInstance.put(`${BASE_URL}/questions/${questionId}`, question);
  return response.data;
}

/**
 * Delete question
 * Admin only (bot must be stopped)
 * @param {string} questionId - Question ID
 * @returns {Promise<Object>} Response with message
 */
export async function deleteQuestion(questionId) {
  const response = await axiosInstance.delete(`${BASE_URL}/questions/${questionId}`);
  return response.data;
}

/**
 * Get all questions for bot
 * Admin only
 * @returns {Promise<Array>} List of questions with options
 */
export async function getQuestions() {
  const response = await axiosInstance.get(`${BASE_URL}/questions`);
  return response.data.questions;
}

/**
 * Reorder questions
 * Admin only (bot must be stopped)
 * @param {Object} questionOrders - Map of question_id to new order
 * @returns {Promise<Array>} Updated list of questions
 */
export async function reorderQuestions(questionOrders) {
  const response = await axiosInstance.put(`${BASE_URL}/questions/reorder`, {
    question_orders: questionOrders
  });
  return response.data.questions;
}

/**
 * Get user responses
 * Admin only
 * @param {number} skip - Number of records to skip (pagination)
 * @param {number} limit - Maximum number of records to return
 * @returns {Promise<Object>} Responses with count
 */
export async function getResponses(skip = 0, limit = 100) {
  const response = await axiosInstance.get(`${BASE_URL}/responses`, {
    params: { skip, limit }
  });
  return response.data;
}

/**
 * Get response statistics
 * Admin only
 * @returns {Promise<Object>} Statistics with total count, completion rate, etc.
 */
export async function getResponseStats() {
  const response = await axiosInstance.get(`${BASE_URL}/responses/stats`);
  return response.data;
}

/**
 * Export responses as CSV
 * Admin only
 * @returns {Promise<Blob>} CSV file blob
 */
export async function exportResponsesCSV() {
  const response = await axiosInstance.get(`${BASE_URL}/responses/export`, {
    responseType: 'blob'
  });
  return response.data;
}

/**
 * Delete all responses for bot
 * Admin only - USE WITH CAUTION
 * @returns {Promise<Object>} Number of deleted responses
 */
export async function deleteAllResponses() {
  const response = await axiosInstance.delete(`${BASE_URL}/responses`);
  return response.data;
}

/**
 * Get answer distribution for each question
 * Admin only
 * @returns {Promise<Object>} Answer distribution statistics
 */
export async function getAnswerDistribution() {
  const response = await axiosInstance.get(`${BASE_URL}/responses/distribution`);
  return response.data;
}

export const telegramBotAPI = {
  createBot,
  getBot,
  updateBot,
  deleteBot,
  startBot,
  stopBot,
  getBotStatus,
  addQuestion,
  updateQuestion,
  deleteQuestion,
  getQuestions,
  reorderQuestions,
  getResponses,
  getResponseStats,
  exportResponsesCSV,
  deleteAllResponses,
  getAnswerDistribution,
};

export default telegramBotAPI;
