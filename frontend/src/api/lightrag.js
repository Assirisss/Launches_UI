import axiosInstance from './axiosInstance';
import { authAPI } from './auth';
import axios from 'axios';

// Используем прокси через наш backend: /api/v1/lightrag
// Это работает и в dev, и в production режиме
// 
// ВАЖНО: Все запросы идут через backend proxy, который:
// 1. Извлекает user_id из JWT токена (переданного через Authorization header)
// 2. Добавляет header LIGHTRAG-WORKSPACE={user_id} к запросам в LightRAG
// 3. Обеспечивает изоляцию данных - каждый пользователь видит только свой workspace
const LIGHTRAG_URL = '/api/v1/lightrag';

// Логирование только в dev режиме для отладки
if (import.meta.env.DEV) {
  console.log('LightRAG API URL:', LIGHTRAG_URL);
}

// Documents API
export const documentsAPI = {
  // Получить список документов с пагинацией
  async getDocuments(page = 1, pageSize = 10, statusFilter = null) {
    const response = await axiosInstance.post(`${LIGHTRAG_URL}/documents/paginated`, {
      page,
      page_size: pageSize,
      status_filter: statusFilter,
      sort_field: 'created_at',
      sort_direction: 'desc'
    });
    return response.data;
  },

  // Загрузить документ (как в LightRAG)
  async uploadDocument(file, onUploadProgress = null) {
    const formData = new FormData();
    formData.append('file', file);
    
    if (import.meta.env.DEV) {
      console.log('Uploading document to:', `${LIGHTRAG_URL}/documents/upload`);
      console.log('File:', file.name, 'Size:', file.size);
    }
    
    const response = await axiosInstance.post(`${LIGHTRAG_URL}/documents/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 300000, // 5 минут для больших файлов
      onUploadProgress: onUploadProgress
        ? (progressEvent) => {
            if (progressEvent.total) {
              const percentCompleted = Math.round((progressEvent.loaded * 100) / progressEvent.total);
              onUploadProgress(percentCompleted);
            }
          }
        : undefined
    });
    
    if (import.meta.env.DEV) {
      console.log('Upload response:', response.data);
    }
    
    return response.data;
  },

  // Удалить документ (как в LightRAG)
  async deleteDocument(docIds, deleteFile = false, deleteLLMCache = false) {
    // LightRAG использует /documents/delete_document с массивом doc_ids в теле запроса
    const url = `${LIGHTRAG_URL}/documents/delete_document`;
    const requestData = { 
      doc_ids: Array.isArray(docIds) ? docIds : [docIds], 
      delete_file: deleteFile, 
      delete_llm_cache: deleteLLMCache 
    };
    
    console.log('Deleting document:', { url, requestData, docIds });
    
    const response = await axiosInstance.delete(url, {
      data: requestData,
      headers: {
        'Content-Type': 'application/json'
      }
    });
    
    console.log('Delete response:', response.data);
    return response.data;
  },

  // Получить статус документа
  async getDocumentStatus(docId) {
    const response = await axiosInstance.get(`${LIGHTRAG_URL}/documents/${docId}/status`);
    return response.data;
  },

  // Сканировать новые документы
  async scanDocuments() {
    const response = await axiosInstance.post(`${LIGHTRAG_URL}/documents/scan`);
    return response.data;
  }
};

// Graph API
export const graphAPI = {
  // Получить полный граф (требует label, используем '*' для всех)
  async getFullGraph(label = '*', maxDepth = 3, maxNodes = 1000) {
    try {
      if (import.meta.env.DEV) {
        console.log('Fetching graph from:', `${LIGHTRAG_URL}/graphs`, { label, maxDepth, maxNodes });
      }
      const response = await axiosInstance.get(`${LIGHTRAG_URL}/graphs`, {
        params: { 
          label,
          max_depth: maxDepth,
          max_nodes: maxNodes
        }
      });
      if (import.meta.env.DEV) {
        console.log('Graph API response received');
      }
      return response.data;
    } catch (error) {
      // If we get 401 with "Invalid token", try to get guest token and retry
      if (error.response?.status === 401) {
        console.warn('401 error for LightRAG, trying to get guest token');
        try {
          // Try to get guest token from LightRAG via our proxy
          // Use axiosInstance to ensure workspace header is set via backend
          const authStatusResponse = await axiosInstance.get(`${LIGHTRAG_URL}/auth-status`);
          
          if (authStatusResponse.data?.access_token) {
            // LightRAG provided a token (guest or regular), use it
            const guestToken = authStatusResponse.data.access_token;
            console.log('Got token from LightRAG, retrying with token');
            // Use axiosInstance to ensure workspace header is set via backend
            const retryResponse = await axiosInstance.get(`${LIGHTRAG_URL}/graphs`, {
              params: { 
                label,
                max_depth: maxDepth,
                max_nodes: maxNodes
              },
              headers: {
                'Authorization': `Bearer ${guestToken}`,
                'Content-Type': 'application/json'
              }
            });
            return retryResponse.data;
          }
        } catch (authError) {
          console.warn('Failed to get guest token or retry failed:', authError);
        }
        
        // If all retries failed, return empty graph data instead of throwing error
        // This allows new users to see an empty graph
        console.warn('All retry attempts failed, returning empty graph');
        return { nodes: [], edges: [] };
      }
      console.error('Graph API error:', error);
      console.error('Error response:', error.response?.data);
      throw error;
    }
  },

  // Получить список меток
  async getLabels() {
    const response = await axiosInstance.get(`${LIGHTRAG_URL}/graph/label/list`);
    return response.data;
  },

  // Поиск по меткам
  async searchLabels(query, limit = 50) {
    const response = await axiosInstance.get(`${LIGHTRAG_URL}/graph/label/search`, {
      params: { query, limit }
    });
    return response.data;
  }
};

