@echo off
title LLM Benchmarking Pro
echo ======================================================
echo   Iniciando LLM Benchmarking Pro...
echo ======================================================
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
    python run_app.py
) else if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
    python run_app.py
) else (
    echo [AVISO] Ambiente virtual nao encontrado. Executando com o Python do sistema...
    python run_app.py
)

pause

