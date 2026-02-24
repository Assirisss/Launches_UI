import axiosInstance from './axiosInstance';

const API_BASE = '/api/v1/funnel';

export const funnelAPI = {
  async getContacts(stage) {
    const params = stage ? { stage } : {};
    const res = await axiosInstance.get(`${API_BASE}/contacts`, { params });
    return res.data;
  },
  async createContact(data) {
    const res = await axiosInstance.post(`${API_BASE}/contacts`, data);
    return res.data;
  },
  async updateContact(id, data) {
    const res = await axiosInstance.put(`${API_BASE}/contacts/${id}`, data);
    return res.data;
  },
  async deleteContact(id) {
    await axiosInstance.delete(`${API_BASE}/contacts/${id}`);
  },
  async promoteToPurchase(id, amount) {
    const res = await axiosInstance.post(`${API_BASE}/contacts/${id}/purchase`, { purchase_amount: amount });
    return res.data;
  },
  async revertToLead(id) {
    const res = await axiosInstance.post(`${API_BASE}/contacts/${id}/revert`);
    return res.data;
  },
  async getStats() {
    const res = await axiosInstance.get(`${API_BASE}/stats`);
    return res.data;
  },
};
