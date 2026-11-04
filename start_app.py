#!/usr/bin/env python
"""
Script de execução do servidor FastAPI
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

project_root = Path(__file__).parent.resolve()
sys.path.insert(0, str(project_root))
os.chdir(project_root)

if __name__ == "__main__":
    import uvicorn
    from server import app

    port = int(os.environ.get("PORT", 8000))
    url = f"http://localhost:{port}"

    print(f"Iniciando servidor FastAPI em {url}...")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    uvicorn.run(app, host="0.0.0.0", port=port)
