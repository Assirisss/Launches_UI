/**
 * API client for user settings
 */
import axiosInstance from './axiosInstance';

const API_BASE = '/api/v1/settings';

/**
 * Get a specific user setting by key
 * @param {string} settingKey - Setting key (e.g., 'post_writer', 'objection_handler')
 * @returns {Promise<Object>} Setting value
 */
export const getSetting = async (settingKey) => {
  try {
    const response = await axiosInstance.get(`${API_BASE}/${settingKey}`);
    // API returns { setting_key: string, value: object }
    return response.data.value;
  } catch (error) {
    // Return null if setting not found (404) - это нормально для новых пользователей
    if (error.response && error.response.status === 404) {
      console.log(`ℹ️ Настройки '${settingKey}' не найдены - будут использованы значения по умолчанию`);
      return null;
    }
    // Для других ошибок выводим детальную информацию
    console.error(`❌ Ошибка при загрузке настроек '${settingKey}':`, error.message);
    throw error;
  }
};

/**
 * Save or update a user setting
 * @param {string} settingKey - Setting key (e.g., 'post_writer', 'objection_handler')
 * @param {Object} settingValue - Setting value
 * @returns {Promise<Object>} Response
 */
export const saveSetting = async (settingKey, settingValue) => {
  const response = await axiosInstance.post(`${API_BASE}/${settingKey}`, {
    value: settingValue
  });
  return response.data;
};

/**
 * Get all settings for the current user
 * @returns {Promise<Object>} All user settings
 */
export const getAllSettings = async () => {
  const response = await axiosInstance.get(API_BASE);
  return response.data.settings;
};

/**
 * Delete a user setting
 * @param {string} settingKey - Setting key to delete
 * @returns {Promise<Object>} Response
 */
export const deleteSetting = async (settingKey) => {
  const response = await axiosInstance.delete(`${API_BASE}/${settingKey}`);
  return response.data;
};
