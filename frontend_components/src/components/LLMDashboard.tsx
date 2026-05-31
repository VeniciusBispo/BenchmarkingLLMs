import React from 'react';
import { ProviderKeyInput } from './ProviderKeyInput';
import { ModelSelector } from './ModelSelector';

export const LLMDashboard: React.FC = () => {
  return (
    <div style={{ maxWidth: '800px', margin: '0 auto', fontFamily: 'sans-serif' }}>
      <h1 style={{ textAlign: 'center' }}>Sistema de Carregamento Dinâmico de LLMs</h1>
      <p style={{ textAlign: 'center', color: '#666' }}>
        Totalmente executado no frontend, sem backend/proxy.
      </p>
      
      <ProviderKeyInput />
      <ModelSelector />
    </div>
  );
};

export default LLMDashboard;
