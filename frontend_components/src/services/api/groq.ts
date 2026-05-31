import { Model } from '../store/useLLMStore';

interface GroqModelResponse {
  id: string;
  object: string;
  created: number;
  owned_by: string;
  active: boolean;
  context_window: number;
}

export async function fetchGroqModels(apiKey: string): Promise<Model[]> {
  const url = `https://api.groq.com/openai/v1/models`;
  
  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${apiKey}`,
        'Content-Type': 'application/json'
      }
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => null);
      throw new Error(errorData?.error?.message || 'Falha ao conectar com a API do Groq. Verifique sua chave e restrições de CORS.');
    }

    const data = await response.json();
    const models: GroqModelResponse[] = data.data || [];

    return models.map((model) => {
      // No momento, os modelos do Groq baseados no OpenAI endpoint são focados em texto
      // Llama 3.2 Vision suporta imagens, mas a API padrão de visão não extrai PDF diretamente sem processamento prévio.
      // Filtramos se contiver "vision" para dar suporte multimodal rudimentar, mas é provável que
      // a maioria não suporte PDF "nativo" (o que engatilhará nossa mensagem de aviso na UI).
      const isPdfSupported = model.id.toLowerCase().includes('vision');
      
      return {
        id: model.id,
        name: model.id, // Groq usa IDs descritivos como llama3-8b-8192
        supportsPDF: isPdfSupported
      };
    });
  } catch (error: any) {
    // Tratativa especial caso o erro seja por CORS (muito comum em chamadas frontend para APIs que não o permitem)
    if (error instanceof TypeError && error.message.includes('Failed to fetch')) {
      throw new Error('Erro de CORS ou rede ao conectar com Groq API. A API pode não permitir chamadas diretas do frontend (Navegador).');
    }
    throw error;
  }
}
