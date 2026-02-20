import axiosInstance from './axiosInstance';

const API_BASE = '/api/v1/audience';

export const audienceAPI = {
  // Subscribers
  async getSubscribers() {
    const res = await axiosInstance.get(`${API_BASE}/subscribers`);
    return res.data;
  },
  async createSubscriber(data) {
    const res = await axiosInstance.post(`${API_BASE}/subscribers`, data);
    return res.data;
  },
  async updateSubscriber(id, data) {
    const res = await axiosInstance.put(`${API_BASE}/subscribers/${id}`, data);
    return res.data;
  },
  async deleteSubscriber(id) {
    await axiosInstance.delete(`${API_BASE}/subscribers/${id}`);
  },

  // Template
  async getTemplate() {
    const res = await axiosInstance.get(`${API_BASE}/template`);
    return res.data;
  },
  async saveTemplate(data) {
    const res = await axiosInstance.post(`${API_BASE}/template`, data);
    return res.data;
  },

  // Answers
  async getAnswers(subscriberId) {
    const res = await axiosInstance.get(`${API_BASE}/subscribers/${subscriberId}/answers`);
    return res.data;
  },
  async saveAnswers(subscriberId, data) {
    const res = await axiosInstance.post(`${API_BASE}/subscribers/${subscriberId}/answers`, data);
    return res.data;
  },

  // Analysis
  async analyze() {
    const res = await axiosInstance.post(`${API_BASE}/analyze`);
    return res.data;
  },
};
