#!/usr/bin/env python
"""
Script de inicialização da aplicação Streamlit
Resolve problemas de path do Python
"""

import os
import sys
from pathlib import Path

# Configurar path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
os.chdir(project_root)

# Importar e executar app
import streamlit as st
from ui.app import *  # noqa

if __name__ == "__main__":
    # A aplicação é executada pelo Streamlit
    pass
