import React, { useState } from 'react';
import { useLLMStore, Provider } from '../store/useLLMStore';

export const ModelSelector: React.FC = () => {
  const { keys, models, loading } = useLLMStore();
  const [selectedModels, setSelectedModels] = useState<Set<string>>(new Set());

  const handleToggleModel = (modelId: string) => {
    const newSelection = new Set(selectedModels);
    if (newSelection.has(modelId)) {
      newSelection.delete(modelId);
    } else {
      newSelection.add(modelId);
    }
    setSelectedModels(newSelection);
  };

  const renderProviderModels = (provider: Provider, label: string) => {
    if (!keys[provider]) return null;

    if (loading[provider]) {
      return <p>Buscando modelos para {label}...</p>;
    }

    const providerModels = models[provider] || [];
    
    // Filtrar apenas os modelos que suportam PDF com base na lógica estabelecida no serviço
    const pdfCompatibleModels = providerModels.filter(m => m.supportsPDF);

    return (
      <div style={{ marginBottom: '20px' }}>
        <h4 style={{ textTransform: 'capitalize', borderBottom: '1px solid #eee', paddingBottom: '5px' }}>
          {label}
        </h4>
        
        {providerModels.length > 0 && pdfCompatibleModels.length === 0 ? (
          <div style={{ padding: '10px', background: '#fff3cd', color: '#856404', borderRadius: '4px' }}>
            Nenhum modelo deste provedor suporta leitura/análise de PDFs nativamente.
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', marginTop: '10px' }}>
            {pdfCompatibleModels.map(model => (
              <label key={model.id} style={{ display: 'flex', alignItems: 'center', gap: '8px', cursor: 'pointer' }}>
                <input 
                  type="checkbox"
                  checked={selectedModels.has(model.id)}
                  onChange={() => handleToggleModel(model.id)}
                />
                <span>
                  <strong>{model.name}</strong> <span style={{ fontSize: '12px', color: '#666' }}>({model.id})</span>
                </span>
              </label>
            ))}
          </div>
        )}
      </div>
    );
  };

  const hasConfiguredProviders = keys.gemini || keys.groq;

  return (
    <div style={{ padding: '20px', border: '1px solid #ddd', borderRadius: '8px', marginTop: '20px' }}>
      <h2>Seleção de Modelos (Compatíveis com PDF)</h2>
      
      {!hasConfiguredProviders && (
        <p style={{ color: '#666' }}>Configure a chave de ao menos um provedor acima para listar os modelos.</p>
      )}

      {renderProviderModels('gemini', 'Google Gemini')}
      {renderProviderModels('groq', 'Groq')}

      {selectedModels.size > 0 && (
        <div style={{ marginTop: '20px', padding: '15px', background: '#f8f9fa', borderRadius: '4px' }}>
          <h4>Modelos Selecionados para Execução:</h4>
          <ul>
            {Array.from(selectedModels).map(id => (
              <li key={id}>{id}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
