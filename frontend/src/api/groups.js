/**
 * Groups API client
 */
import axiosInstance from './axiosInstance';

const BASE_URL = '/api/v1/groups';

export async function createGroup(name) {
  const response = await axiosInstance.post(BASE_URL, { name });
  return response.data;
}

export async function getMyGroup() {
  const response = await axiosInstance.get(`${BASE_URL}/my`);
  return response.data;
}

export async function joinGroup(inviteCode) {
  const response = await axiosInstance.post(`${BASE_URL}/join`, { invite_code: inviteCode });
  return response.data;
}

export async function leaveGroup() {
  const response = await axiosInstance.post(`${BASE_URL}/leave`);
  return response.data;
}

export async function getGroupMembers(groupId) {
  const response = await axiosInstance.get(`${BASE_URL}/${groupId}/members`);
  return response.data;
}

export async function removeMember(groupId, userId) {
  const response = await axiosInstance.delete(`${BASE_URL}/${groupId}/members/${userId}`);
  return response.data;
}

export async function regenerateInviteCode(groupId) {
  const response = await axiosInstance.post(`${BASE_URL}/${groupId}/regenerate-code`);
  return response.data;
}

export async function listAllGroups() {
  const response = await axiosInstance.get(BASE_URL);
  return response.data;
}

export async function deleteGroup(groupId) {
  const response = await axiosInstance.delete(`${BASE_URL}/${groupId}`);
  return response.data;
}

const groupsAPI = {
  createGroup,
  getMyGroup,
  joinGroup,
  leaveGroup,
  getGroupMembers,
  removeMember,
  regenerateInviteCode,
  listAllGroups,
  deleteGroup,
};

export default groupsAPI;
