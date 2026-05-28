import os
import sys
import streamlit as st
from pathlib import Path

# Setup page config (MUST be the first streamlit call in the entrypoint)
st.set_page_config(
    page_title="LLM Benchmarking Pro",
    layout="wide",
    page_icon="🚀",
    initial_sidebar_state="expanded"
)

# Adicionar raiz do projeto ao path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Import ui.app to run the application
import ui.app
