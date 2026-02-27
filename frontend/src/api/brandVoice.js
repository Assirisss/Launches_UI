import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1';

export const brandVoiceAPI = {
  async getAll() {
    const res = await axiosInstance.get(`${API_PREFIX}/brand-voice/`);
    return res.data;
  },

  async analyze(posts, name) {
    const res = await axiosInstance.post(`${API_PREFIX}/brand-voice/analyze`, { posts, name });
    return res.data;
  },

  async update(id, { name, brand_dna }) {
    const res = await axiosInstance.put(`${API_PREFIX}/brand-voice/${id}`, { name, brand_dna });
    return res.data;
  },

  async delete(id) {
    const res = await axiosInstance.delete(`${API_PREFIX}/brand-voice/${id}`);
    return res.data;
  },
};
