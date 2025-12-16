import { create } from 'zustand';

export const useSettingsStore = create((set, get) => ({
  // Graph settings
  graphQueryMaxDepth: 2,
  graphMaxNodes: 100,
  backendMaxGraphNodes: 500,
  graphLayoutMaxIterations: 100,
  
  // Display settings
  showPropertyPanel: true,
  showNodeSearchBar: true,
  showNodeLabel: true,
  showEdgeLabel: false,
  showLegend: false,
  
  // Interaction settings
  enableNodeDrag: true,
  enableEdgeEvents: true,
  enableHideUnselectedEdges: false,
  
  // Edge settings
  minEdgeSize: 1,
  maxEdgeSize: 5,
  
  // Theme
  theme: 'dark',
  
  // Health check
  enableHealthCheck: false,
  
  // API key
  apiKey: null,
  
  // Actions
  setGraphQueryMaxDepth: (depth) => set({ graphQueryMaxDepth: depth }),
  setGraphMaxNodes: (nodes, triggerReload = false) => {
    set({ graphMaxNodes: nodes });
    if (triggerReload) {
      // Trigger graph reload if needed
      const currentLabel = get().queryLabel;
      set({ queryLabel: '' });
      setTimeout(() => set({ queryLabel: currentLabel }), 100);
    }
  },
  setGraphLayoutMaxIterations: (iterations) => set({ graphLayoutMaxIterations: iterations }),
  
  setShowPropertyPanel: (show) => set({ showPropertyPanel: show }),
  setShowNodeSearchBar: (show) => set({ showNodeSearchBar: show }),
  setShowNodeLabel: (show) => set({ showNodeLabel: show }),
  setShowEdgeLabel: (show) => set({ showEdgeLabel: show }),
  setShowLegend: (show) => set({ showLegend: show }),
  
  setEnableNodeDrag: (enable) => set({ enableNodeDrag: enable }),
  setEnableEdgeEvents: (enable) => set({ enableEdgeEvents: enable }),
  setEnableHideUnselectedEdges: (enable) => set({ enableHideUnselectedEdges: enable }),
  
  setMinEdgeSize: (size) => set({ minEdgeSize: size }),
  setMaxEdgeSize: (size) => set({ maxEdgeSize: size }),
  
  setTheme: (theme) => set({ theme }),
  
  setApiKey: (key) => set({ apiKey: key }),
  
  // Graph query label
  queryLabel: '*',
  setQueryLabel: (label) => set({ queryLabel: label }),
  
  // Search label dropdown refresh trigger
  searchLabelDropdownRefreshTrigger: 0,
  setSearchLabelDropdownRefreshTrigger: (trigger) => set({ searchLabelDropdownRefreshTrigger: trigger }),
  
  // Language
  language: 'en',
  setLanguage: (lang) => set({ language: lang }),
  
  // Query settings (for retrieval testing)
  querySettings: {
    mode: 'mix',
    top_k: 40,
    chunk_top_k: 20,
    max_entity_tokens: 6000,
    max_relation_tokens: 8000,
    max_total_tokens: 30000,
  },
  updateQuerySettings: (settings) => set((state) => ({
    querySettings: { ...state.querySettings, ...settings }
  })),
  
  // User prompt history
  userPromptHistory: [],
  setUserPromptHistory: (history) => set({ userPromptHistory: history }),
}));

