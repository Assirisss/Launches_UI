import axios from 'axios';

// Используем прокси через наш backend: /api/v1/lightrag
// Это работает и в dev, и в production режиме
const LIGHTRAG_URL = '/api/v1/lightrag';

// Логирование только в dev режиме для отладки
if (import.meta.env.DEV) {
  console.log('LightRAG API URL:', LIGHTRAG_URL);
}

// Documents API
export const documentsAPI = {
  // Получить список документов с пагинацией
  async getDocuments(page = 1, pageSize = 10, statusFilter = null) {
    const response = await axios.post(`${LIGHTRAG_URL}/documents/paginated`, {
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
    
    const response = await axios.post(`${LIGHTRAG_URL}/documents/upload`, formData, {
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
    
    const response = await axios.delete(url, {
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
    const response = await axios.get(`${LIGHTRAG_URL}/documents/${docId}/status`);
    return response.data;
  },

  // Сканировать новые документы
  async scanDocuments() {
    const response = await axios.post(`${LIGHTRAG_URL}/documents/scan`);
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
      const response = await axios.get(`${LIGHTRAG_URL}/graphs`, {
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
      console.error('Graph API error:', error);
      console.error('Error response:', error.response?.data);
      throw error;
    }
  },

  // Получить список меток
  async getLabels() {
    const response = await axios.get(`${LIGHTRAG_URL}/graph/label/list`);
    return response.data;
  },

  // Поиск по меткам
  async searchLabels(query, limit = 50) {
    const response = await axios.get(`${LIGHTRAG_URL}/graph/label/search`, {
      params: { query, limit }
    });
    return response.data;
  }
};

