import React, { useState } from 'react';
import { useLLMStore, Provider } from '../store/useLLMStore';

export const ProviderKeyInput: React.FC = () => {
  const { keys, setKey, removeKey, loading, errors } = useLLMStore();
  
  // Local state para inputs de forma controlada antes de salvar no store
  const [localKeys, setLocalKeys] = useState<{ gemini: string; groq: string }>({
    gemini: keys.gemini,
    groq: keys.groq,
  });

  const handleSave = (provider: Provider) => {
    setKey(provider, localKeys[provider]);
  };

  const handleRemove = (provider: Provider) => {
    setLocalKeys(prev => ({ ...prev, [provider]: '' }));
    removeKey(provider);
  };

  const renderProviderConfig = (provider: Provider, label: string) => (
    <div style={{ marginBottom: '20px', padding: '15px', border: '1px solid #ddd', borderRadius: '8px' }}>
      <h3>{label}</h3>
      <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
        <input
          type="password"
          placeholder={`Cole sua API Key do ${label}`}
          value={localKeys[provider]}
          onChange={(e) => setLocalKeys({ ...localKeys, [provider]: e.target.value })}
          style={{ padding: '8px', flex: 1, borderRadius: '4px', border: '1px solid #ccc' }}
        />
        <button 
          onClick={() => handleSave(provider)} 
          disabled={loading[provider]}
          style={{ padding: '8px 16px', background: '#007bff', color: '#fff', border: 'none', borderRadius: '4px', cursor: 'pointer' }}
        >
          {loading[provider] ? 'Carregando...' : 'Salvar & Conectar'}
        </button>
        {keys[provider] && (
          <button 
            onClick={() => handleRemove(provider)}
            style={{ padding: '8px 16px', background: '#dc3545', color: '#fff', border: 'none', borderRadius: '4px', cursor: 'pointer' }}
          >
            Remover
          </button>
        )}
      </div>
      {errors[provider] && (
        <p style={{ color: 'red', fontSize: '14px', marginTop: '10px' }}>
          Erro: {errors[provider]}
        </p>
      )}
      {keys[provider] && !errors[provider] && !loading[provider] && (
        <p style={{ color: 'green', fontSize: '14px', marginTop: '10px' }}>
          ✓ Chave configurada e modelos carregados.
        </p>
      )}
    </div>
  );

  return (
    <div>
      <h2>Configuração de Provedores</h2>
      {renderProviderConfig('gemini', 'Google Gemini')}
      {renderProviderConfig('groq', 'Groq')}
    </div>
  );
};
