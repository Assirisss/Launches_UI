import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1';

export const contentPlanAPI = {
  async getPosts() {
    const response = await axiosInstance.get(`${API_PREFIX}/content-plan/posts`);
    return response.data;
  },

  async createPost(data) {
    const response = await axiosInstance.post(`${API_PREFIX}/content-plan/posts`, data);
    return response.data;
  },

  async updatePost(id, data) {
    const response = await axiosInstance.put(`${API_PREFIX}/content-plan/posts/${id}`, data);
    return response.data;
  },

  async deletePost(id) {
    await axiosInstance.delete(`${API_PREFIX}/content-plan/posts/${id}`);
  },
};
