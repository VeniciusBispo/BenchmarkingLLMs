#!/usr/bin/env python
"""
Script de execução da aplicação Streamlit com diagnostics
Verifica dependencies, paths e inicia a aplicação
"""

import os
import sys
import subprocess
from pathlib import Path

def check_environment():
    """Verifica se o ambiente está configurado corretamente"""
    print("=" * 60)
    print("🔍 VERIFICANDO AMBIENTE")
    print("=" * 60)
    
    # 1. Verificar Python version
    print(f"✅ Python version: {sys.version}")
    
    # 2. Verificar project root
    project_root = Path(__file__).parent
    print(f"✅ Project root: {project_root}")
    
    # 3. Verificar arquivos críticos
    critical_files = [
        "src/__init__.py",
        "src/logger.py",
        "src/container.py",
        "ui/app.py",
        "ui/components/sidebar.py",
        "requirements.txt",
    ]
    
    print("\n📁 Verificando arquivos críticos:")
    all_exist = True
    for file in critical_files:
        path = project_root / file
        exists = "✅" if path.exists() else "❌"
        print(f"  {exists} {file}")
        if not path.exists():
            all_exist = False
    
    if not all_exist:
        print("\n⚠️  Alguns arquivos estão faltando!")
        return False
    
    # 4. Verificar imports
    print("\n🐍 Verificando imports:")
    try:
        sys.path.insert(0, str(project_root))
        from src.logger import logger
        print("  ✅ src.logger")
        from src.container import Container
        print("  ✅ src.container")
        from ui.components.sidebar import render_sidebar
        print("  ✅ ui.components.sidebar")
        print("\n✅ TODOS OS IMPORTS FUNCIONANDO!")
        return True
    except Exception as e:
        print(f"\n❌ ERRO ao importar: {e}")
        return False

def start_streamlit():
    """Inicia a aplicação Streamlit"""
    print("\n" + "=" * 60)
    print("🚀 INICIANDO STREAMLIT")
    print("=" * 60)
    print("\n📱 Acesse a aplicação em: http://localhost:8501")
    print("🛑 Pressione Ctrl+C para parar a aplicação\n")
    
    project_root = Path(__file__).parent
    os.chdir(project_root)
    
    try:
        subprocess.run(
            [sys.executable, "-m", "streamlit", "run", "ui/app.py"],
            cwd=project_root
        )
    except KeyboardInterrupt:
        print("\n\n👋 Aplicação encerrada!")
    except Exception as e:
        print(f"\n❌ ERRO ao iniciar Streamlit: {e}")
        return False
    
    return True

if __name__ == "__main__":
    if check_environment():
        start_streamlit()
    else:
        print("\n❌ Ambiente não está corretamente configurado!")
        print("Por favor, verifique os arquivos e tente novamente.")
        sys.exit(1)
