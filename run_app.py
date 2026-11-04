#!/usr/bin/env python
"""
Script de inicialização da aplicação Web (FastAPI)
Substitui o Streamlit por uma interface web moderna, rápida e 100% confiável.
"""

import os
import sys
import webbrowser
from pathlib import Path

# Ajustar encoding no Windows
if sys.platform.startswith("win"):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Configurar path
project_root = Path(__file__).parent.resolve()
sys.path.insert(0, str(project_root))
os.chdir(project_root)

if __name__ == "__main__":
    import uvicorn
    from server import app

    port = int(os.environ.get("PORT", 8000))
    url = f"http://localhost:{port}"

    print("=" * 60)
    print("  LLM Benchmarking Pro - Servidor FastAPI")
    print("=" * 60)
    print(f"\nAcesse no seu navegador: {url}")
    print("Pressione Ctrl+C para encerrar o servidor\n")

    # Abre o navegador automaticamente
    try:
        webbrowser.open(url)
    except Exception:
        pass

    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")
