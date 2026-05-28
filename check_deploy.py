#!/usr/bin/env python
"""
Script para preparar o projeto para deploy no Streamlit Cloud
Verifica tudo antes de fazer push
"""

import os
import sys
from pathlib import Path

def check_deployment_ready():
    """Verifica se tudo está pronto para deploy"""
    
    print("=" * 60)
    print("🚀 VERIFICAÇÃO PRÉ-DEPLOY")
    print("=" * 60)
    
    checks = []
    
    # 1. Verificar .git
    if Path(".git").exists():
        checks.append(("✅", "Repositório Git inicializado"))
    else:
        checks.append(("⚠️", "Git não inicializado - run: git init"))
    
    # 2. Verificar requirements.txt
    if Path("requirements.txt").exists():
        checks.append(("✅", "requirements.txt encontrado"))
    else:
        checks.append(("❌", "requirements.txt MISSING"))
    
    # 3. Verificar .streamlit/config.toml
    if Path(".streamlit/config.toml").exists():
        checks.append(("✅", ".streamlit/config.toml configurado"))
    else:
        checks.append(("❌", ".streamlit/config.toml MISSING"))
    
    # 4. Verificar ui/app.py
    if Path("ui/app.py").exists():
        with open("ui/app.py", "r", encoding="utf-8") as f:
            content = f.read()
            if "sys.path.insert" in content:
                checks.append(("✅", "ui/app.py com sys.path configurado"))
            else:
                checks.append(("⚠️", "ui/app.py pode ter issue de import"))
    else:
        checks.append(("❌", "ui/app.py MISSING"))
    
    # 5. Verificar .env não no git
    if Path(".env").exists() and Path(".git").exists():
        with open(".gitignore", "r", encoding="utf-8") as f:
            if ".env" in f.read():
                checks.append(("✅", ".env no .gitignore (seguro)"))
            else:
                checks.append(("❌", ".env NÃO está no .gitignore - RISCO!"))
    
    # 6. Verificar .streamlit/secrets.toml
    if Path(".streamlit").exists():
        if Path(".streamlit/.gitignore").exists():
            checks.append(("✅", ".streamlit/.gitignore existe"))
        else:
            checks.append(("⚠️", "Criar .streamlit/.gitignore com secrets.toml"))
    
    # Print resultados
    print()
    for icon, msg in checks:
        print(f"{icon} {msg}")
    
    # Verificar se tudo está ok
    errors = sum(1 for icon, _ in checks if icon == "❌")
    warnings = sum(1 for icon, _ in checks if icon == "⚠️")
    
    print()
    print("=" * 60)
    
    if errors == 0:
        print("✅ PROJETO PRONTO PARA DEPLOY!")
        print()
        print("Próximos passos:")
        print("1. git add .")
        print("2. git commit -m 'Deploy setup'")
        print("3. git push origin main")
        print("4. Abrir https://share.streamlit.io")
        print("5. Conectar repositório")
        return True
    else:
        print(f"❌ {errors} erro(s) encontrado(s)")
        if warnings > 0:
            print(f"⚠️ {warnings} aviso(s)")
        return False

if __name__ == "__main__":
    ready = check_deployment_ready()
    sys.exit(0 if ready else 1)
