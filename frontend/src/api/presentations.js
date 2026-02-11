import axiosInstance from './axiosInstance';

const API_BASE = '/api/v1/presentations';

export const presentationsAPI = {
  async create(title = 'Без названия', slidesData = null) {
    const response = await axiosInstance.post(API_BASE, { title, slides_data: slidesData });
    return response.data;
  },

  async list() {
    const response = await axiosInstance.get(API_BASE);
    return response.data;
  },

  async get(id) {
    const response = await axiosInstance.get(`${API_BASE}/${id}`);
    return response.data;
  },

  async update(id, data) {
    const response = await axiosInstance.put(`${API_BASE}/${id}`, data);
    return response.data;
  },

  async delete(id) {
    await axiosInstance.delete(`${API_BASE}/${id}`);
  },

  async generateContent(topic, slideContext = null) {
    const response = await axiosInstance.post(`${API_BASE}/generate-content`, {
      topic,
      slide_context: slideContext,
    });
    return response.data;
  },

  async uploadImage(file) {
    const formData = new FormData();
    formData.append('file', file);
    const response = await axiosInstance.post(`${API_BASE}/upload-image`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    });
    return response.data;
  },

  async listShared() {
    const response = await axiosInstance.get(`${API_BASE}/shared`);
    return response.data;
  },

  async toggleShare(id, isShared) {
    const response = await axiosInstance.post(`${API_BASE}/${id}/share`, { is_shared: isShared });
    return response.data;
  },

  async listTemplates() {
    const response = await axiosInstance.get(`${API_BASE}/templates`);
    return response.data;
  },

  async createTemplate(title, slidesData) {
    const response = await axiosInstance.post(`${API_BASE}/templates`, {
      title,
      slides_data: slidesData,
    });
    return response.data;
  },

  async deleteTemplate(id) {
    await axiosInstance.delete(`${API_BASE}/templates/${id}`);
  },
};
