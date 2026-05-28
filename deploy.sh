#!/bin/bash
# Deploy script for Streamlit Cloud
# Usage: ./deploy.sh

set -e

echo "============================================================"
echo "🚀 DEPLOY SCRIPT - Streamlit Cloud"
echo "============================================================"
echo ""

# 1. Check if it's a Git repository
if [ ! -d .git ]; then
    echo "❌ Not a Git repository"
    echo "Run first: git init"
    exit 1
fi

# 2. Run deployment checks
echo "📋 Verificando readiness..."
python check_deploy.py

# 3. Show Git status
echo ""
echo "📌 Status do Git:"
git status

# 4. Ask for confirmation
echo ""
read -p "Deseja fazer push dessas mudanças? (s/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Ss]$ ]]; then
    echo "Abortado."
    exit 0
fi

# 5. Add, commit and push
echo ""
echo "🔄 Fazendo commit..."
git add .
git commit -m "Deploy: Atualização de código e configurações"

echo ""
echo "📤 Fazendo push para GitHub..."
git push origin main

if [ $? -eq 0 ]; then
    echo ""
    echo "============================================================"
    echo "✅ PUSH REALIZADO COM SUCESSO!"
    echo "============================================================"
    echo ""
    echo "🚀 Próximos passos:"
    echo "1. Abra https://share.streamlit.io"
    echo "2. Clique em 'New app'"
    echo "3. Selecione seu repositório GitHub"
    echo "4. Branch: main"
    echo "5. File: ui/app.py"
    echo ""
    echo "📖 Para configurar Secrets:"
    echo "   Veja DEPLOY.md para instruções detalhadas"
    echo ""
else
    echo "❌ Erro ao fazer push"
    exit 1
fi
