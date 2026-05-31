import { create } from 'zustand';
import { fetchGeminiModels } from '../services/api/gemini';
import { fetchGroqModels } from '../services/api/groq';

export type Provider = 'gemini' | 'groq';

export interface Model {
  id: string;
  name: string;
  supportsPDF: boolean;
}

interface LLMState {
  keys: Record<Provider, string>;
  models: Record<Provider, Model[]>;
  loading: Record<Provider, boolean>;
  errors: Record<Provider, string | null>;
  setKey: (provider: Provider, key: string) => void;
  removeKey: (provider: Provider) => void;
  loadModels: (provider: Provider) => Promise<void>;
  getSelectedModels: (provider: Provider) => Model[];
}

export const useLLMStore = create<LLMState>((set, get) => ({
  keys: {
    gemini: '',
    groq: '',
  },
  models: {
    gemini: [],
    groq: [],
  },
  loading: {
    gemini: false,
    groq: false,
  },
  errors: {
    gemini: null,
    groq: null,
  },

  setKey: (provider: Provider, key: string) => {
    set((state) => ({
      keys: { ...state.keys, [provider]: key },
    }));
    // Automaticamente recarrega os modelos quando a chave muda
    if (key.trim() !== '') {
      get().loadModels(provider);
    } else {
      // Limpa modelos se a chave for removida
      set((state) => ({
        models: { ...state.models, [provider]: [] },
        errors: { ...state.errors, [provider]: null }
      }));
    }
  },

  removeKey: (provider: Provider) => {
    set((state) => ({
      keys: { ...state.keys, [provider]: '' },
      models: { ...state.models, [provider]: [] },
      errors: { ...state.errors, [provider]: null }
    }));
  },

  loadModels: async (provider: Provider) => {
    const key = get().keys[provider];
    if (!key) return;

    set((state) => ({
      loading: { ...state.loading, [provider]: true },
      errors: { ...state.errors, [provider]: null },
    }));

    try {
      let fetchedModels: Model[] = [];
      if (provider === 'gemini') {
        fetchedModels = await fetchGeminiModels(key);
      } else if (provider === 'groq') {
        fetchedModels = await fetchGroqModels(key);
      }

      set((state) => ({
        models: { ...state.models, [provider]: fetchedModels },
        loading: { ...state.loading, [provider]: false },
      }));
    } catch (error: any) {
      set((state) => ({
        errors: { ...state.errors, [provider]: error.message || 'Erro ao carregar modelos' },
        loading: { ...state.loading, [provider]: false },
        models: { ...state.models, [provider]: [] } // Clear models on error
      }));
    }
  },

  getSelectedModels: (provider: Provider) => {
    return get().models[provider].filter((m) => m.supportsPDF);
  },
}));
