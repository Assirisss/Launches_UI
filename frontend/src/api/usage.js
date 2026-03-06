import axiosInstance from './axiosInstance';

const usageAPI = {
  async getMyUsage() {
    const response = await axiosInstance.get('/api/v1/usage/stats');
    return response.data;
  },

  async getAllUsersUsage() {
    const response = await axiosInstance.get('/api/v1/usage/admin/users');
    return response.data;
  },

  async setUserLimits(userId, usageType, dailyLimit, monthlyLimit) {
    const response = await axiosInstance.post('/api/v1/usage/admin/limits', {
      user_id: userId,
      usage_type: usageType,
      daily_limit: dailyLimit,
      monthly_limit: monthlyLimit,
    });
    return response.data;
  },

  async resetUserLimits(userId, usageType) {
    const response = await axiosInstance.delete(`/api/v1/usage/admin/limits/${userId}/${usageType}`);
    return response.data;
  },

  async setBulkLimits(usageType, dailyLimit, monthlyLimit) {
    const response = await axiosInstance.post('/api/v1/usage/admin/bulk-limits', {
      usage_type: usageType,
      daily_limit: dailyLimit,
      monthly_limit: monthlyLimit,
    });
    return response.data;
  },
};

export default usageAPI;
