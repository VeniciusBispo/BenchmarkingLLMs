"""
Aplicação principal - LLM Benchmarking Pro

Entrada principal refatorada para usar componentes modulares.
Arquitetura limpa: apenas 50 linhas!
"""

import os
import sys
import warnings
from pathlib import Path

# Adicionar raiz do projeto ao path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st

# Suppress warnings
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["LITELLM_LOG"] = "ERROR"
warnings.filterwarnings("ignore")

# Imports do projeto
from src.logger import logger
from src.utils.env_manager import env_manager
from ui.components.sidebar import render_sidebar

# Configuração do Streamlit
st.set_page_config(
    page_title="LLM Benchmarking Pro",
    layout="wide",
    page_icon="🚀",
    initial_sidebar_state="expanded",
)

# Logger da app principal
log = logger.getChild("app")

# Carregar variáveis de ambiente
env_manager.load()

# CSS customizado
def inject_custom_css(dark_mode: bool = True):
    """Injeta CSS customizado para tema"""
    if dark_mode:
        theme_color = "#00d4ff"
        bg = "#0e1117"
        text = "#e0e0e0"
    else:
        theme_color = "#0072ff"
        bg = "#f0f2f6"
        text = "#1a1a2e"

    st.markdown(
        f"""
    <style>
    .stApp {{ background-color: {bg}; color: {text}; }}
    .stButton>button {{
        background: linear-gradient(135deg, {theme_color}, #0072ff);
        color: white; border-radius: 12px; border: none;
        font-weight: 700; transition: all 0.3s ease;
    }}
    .stButton>button:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(0, 212, 255, 0.4);
    }}
    </style>
    """,
        unsafe_allow_html=True,
    )


# Setup da aplicação
inject_custom_css(st.session_state.get("dark_mode", True))

# Renderizar sidebar
render_sidebar()

# Conteúdo principal
st.markdown("# 🚀 LLM Benchmarking Pro")
st.markdown("### Sistema de Benchmarking para Extração de ATAs com LLMs")

st.divider()

# Dashboard inicial
col1, col2, col3 = st.columns(3)

with col1:
    st.metric("Estado", "✅ Pronto")

with col2:
    from src.utils.env_manager import env_manager

    apis_ok = env_manager.get_configured_count()
    st.metric("APIs Configuradas", f"{apis_ok}/4")

with col3:
    st.metric("Versão", "1.0.0")

st.divider()

# Info sobre projeto
st.markdown(
    """
## 📊 O que é Benchmarking?

Benchmarking é o processo de avaliar e comparar o desempenho de diferentes modelos
em uma tarefa específica. Neste caso, estamos comparando modelos de IA (LLMs) 
na **extração de informações de ATAs** (Atas de Reunião).

### Métricas Avaliadas

- **Levenshtein**: Mede a distância mínima de edições entre textos (0-100%)
- **Cosseno**: Compara similaridade semântica entre vetores (0-1)
- **Custo**: Preço cobrado pela API (USD)
- **Latência**: Tempo de resposta do modelo (segundos)
- **LaTeX**: Validação sintática do documento gerado

---

## 🎯 Como Usar

1. **Configure suas API Keys** na barra lateral (grátis no Google e Groq)
2. **Selecione os modelos** que deseja comparar
3. **Faça upload da ATA** (PDF) e cole o **gabarito** (texto esperado)
4. **Clique em "Iniciar Benchmarking"** e aguarde os resultados
5. **Analise gráficos e dados** de performance de cada modelo
6. **Exporte resultados** em CSV, JSON, Excel ou LaTeX

---

## 📚 Documentação

- [GitHub](https://github.com)
- [Relatório do Projeto](./RELATORIO_PROJETO.md)
- [Melhorias Recomendadas](./MELHORIAS_RECOMENDADAS.md)

---

**Desenvolvido com ❤️ para TCC | v1.0.0**
""",
    unsafe_allow_html=True,
)

log.info("App loaded successfully")
