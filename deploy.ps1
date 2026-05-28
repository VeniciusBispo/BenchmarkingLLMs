#!/usr/bin/env powershell
<#
.SYNOPSIS
    Script para preparar e fazer deploy no Streamlit Cloud
.DESCRIPTION
    Automatiza o processo de push para GitHub e deployment
.EXAMPLE
    .\deploy.ps1
#>

Write-Host "=" * 60
Write-Host "🚀 DEPLOY SCRIPT - Streamlit Cloud"
Write-Host "=" * 60
Write-Host ""

# 1. Verificar se está em um repositório Git
if (-not (Test-Path .git)) {
    Write-Host "❌ Não é um repositório Git" -ForegroundColor Red
    Write-Host "Execute primeiro: git init" -ForegroundColor Yellow
    exit 1
}

# 2. Rodar verificações de deployment
Write-Host "📋 Verificando readiness..." -ForegroundColor Cyan
python check_deploy.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Falhas na verificação" -ForegroundColor Red
    exit 1
}

# 3. Verificar status do Git
Write-Host ""
Write-Host "📌 Status do Git:" -ForegroundColor Cyan
git status

# 4. Perguntar se quer continuar
Write-Host ""
$response = Read-Host "Deseja fazer push dessas mudanças? (s/n)"

if ($response -ne "s") {
    Write-Host "Abortado." -ForegroundColor Yellow
    exit 0
}

# 5. Add, commit e push
Write-Host ""
Write-Host "🔄 Fazendo commit..." -ForegroundColor Cyan
git add .
git commit -m "Deploy: Atualização de código e configurações"

Write-Host ""
Write-Host "📤 Fazendo push para GitHub..." -ForegroundColor Cyan
git push origin main

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "=" * 60
    Write-Host "✅ PUSH REALIZADO COM SUCESSO!" -ForegroundColor Green
    Write-Host "=" * 60
    Write-Host ""
    Write-Host "🚀 Próximos passos:" -ForegroundColor Green
    Write-Host "1. Abra https://share.streamlit.io"
    Write-Host "2. Clique em 'New app'"
    Write-Host "3. Selecione seu repositório GitHub"
    Write-Host "4. Branch: main"
    Write-Host "5. File: ui/app.py"
    Write-Host ""
    Write-Host "📖 Para configurar Secrets:" -ForegroundColor Cyan
    Write-Host "   Veja DEPLOY.md para instruções detalhadas"
    Write-Host ""
}
else {
    Write-Host "❌ Erro ao fazer push" -ForegroundColor Red
    exit 1
}
