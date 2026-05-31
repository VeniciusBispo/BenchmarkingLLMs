import { Model } from '../store/useLLMStore';

interface GeminiModelResponse {
  name: string;
  version: string;
  displayName: string;
  description: string;
  inputTokenLimit: number;
  outputTokenLimit: number;
  supportedGenerationMethods: string[];
}

export async function fetchGeminiModels(apiKey: string): Promise<Model[]> {
  const url = `https://generativelanguage.googleapis.com/v1beta/models?key=${apiKey}`;
  
  const response = await fetch(url);
  
  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new Error(errorData?.error?.message || 'Falha ao conectar com a API do Gemini. Verifique sua chave.');
  }

  const data = await response.json();
  const models: GeminiModelResponse[] = data.models || [];

  return models.map((model) => {
    // Modelos Gemini que suportam arquivos/documentos complexos (PDFs) geralmente são os 1.5 Pro ou Flash
    // Vamos considerar que modelos que possuem "gemini-1.5" ou especificamente declaram suporte na API podem ler PDFs.
    // Nota: Atualmente, todos os modelos gemini-1.5 suportam File API (PDFs).
    const isPdfSupported = model.name.includes('gemini-1.5') || model.name.includes('gemini-exp');
    
    return {
      id: model.name,
      name: model.displayName || model.name.replace('models/', ''),
      supportsPDF: isPdfSupported
    };
  });
}
