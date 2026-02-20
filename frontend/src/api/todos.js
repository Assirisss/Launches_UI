import axiosInstance from './axiosInstance';

const API_PREFIX = '/api/v1';

export const todosAPI = {
  async getTodos() {
    const response = await axiosInstance.get(`${API_PREFIX}/todos`);
    return response.data;
  },

  async createTodo(title) {
    const response = await axiosInstance.post(`${API_PREFIX}/todos`, { title });
    return response.data;
  },

  async updateTodo(id, data) {
    const response = await axiosInstance.put(`${API_PREFIX}/todos/${id}`, data);
    return response.data;
  },

  async deleteTodo(id) {
    await axiosInstance.delete(`${API_PREFIX}/todos/${id}`);
  },

  async toggleTodo(id) {
    const response = await axiosInstance.patch(`${API_PREFIX}/todos/${id}/toggle`);
    return response.data;
  },
};
