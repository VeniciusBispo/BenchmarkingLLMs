# 🚀 Guia de Deployment

## Opção 1: Streamlit Community Cloud (Recomendado - Gratuito)

### Passo 1: Preparar GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git push origin main
```

### Passo 2: Conectar ao Streamlit Cloud
1. Vá para https://share.streamlit.io
2. Clique em "New app"
3. Selecione seu repositório GitHub
4. Escolha a branch: `main`
5. Define o file path: `ui/app.py`

### Passo 3: Configurar Secrets (no Streamlit Cloud)
1. Click "Advanced settings"
2. Copie as variáveis de `.env`:
```
GEMINI_API_KEY = "sua_chave"
GROQ_API_KEY = "sua_chave"
```

3. O Streamlit salva em `.streamlit/secrets.toml` (não no git)

### Custo: **GRÁTIS**
- Unlimited apps
- Unlimited traffic
- Community support

---

## Opção 2: Netlify (Com Limitações)

**⚠️ Nota:** Netlify é para sites estáticos. Para Streamlit funcionar, é necessário usar funções serverless ou um backend externo. Não é ideal, mas pode funcionar com limitações.

### Não Recomendado para esta aplicação
- Streamlit precisa de conexão WebSocket (Netlify tem limitações)
- Melhor usar Streamlit Cloud

---

## Opção 3: GitHub Pages (Apenas Documentação)

Para hospedar a documentação (README, CONTRIBUTING, etc):

```bash
# Ativar GitHub Pages
# 1. Ir em Settings do repositório
# 2. Pages -> Deploy from branch
# 3. Escolher branch: main
# 4. Folder: / (root)
```

A documentação estará em: `https://username.github.io/benchmarking-llms`

---

## Opção 4: Render.com (Alternativa Paga)

```bash
# 1. Criar Web Service no Render
# 2. Conectar repositório GitHub
# 3. Build command: pip install -r requirements.txt
# 4. Start command: streamlit run ui/app.py --server.port 10000
```

Custo: ~$7-12/mês para app simples

---

## Opção 5: Railway.app (Alternativa Paga)

```bash
# 1. Criar projeto no Railway
# 2. Conectar GitHub
# 3. Configurar variáveis de ambiente
# 4. Deploy automático
```

Custo: ~$5/mês após trial gratuito

---

## ✅ Implementação Completa (Recomendada)

### Setup Streamlit Cloud + GitHub Pages

#### Passo 1: Streamlit Cloud (Aplicação)
```bash
git push origin main
# Abrir https://share.streamlit.io
# Conectar repositório
# Deploy em minutos
```

#### Passo 2: GitHub Actions (Documentação)
Arquivo criado: `.github/workflows/docs.yml`

```bash
git push origin main
# GitHub Actions gera documentação automaticamente
# Documentação em: https://username.github.io/benchmarking-llms
```

#### Passo 3: Configurar Secrets
No repositório GitHub:
1. Settings → Secrets and variables → Actions
2. Adicionar secrets (não necessários para Streamlit Cloud, mas bom ter):
   ```
   GEMINI_API_KEY
   GROQ_API_KEY
   ```

---

## 📋 Checklist de Deployment

### Para Streamlit Community Cloud
- [ ] Repositório público no GitHub
- [ ] `requirements.txt` atualizado
- [ ] `.streamlit/config.toml` configurado
- [ ] `.streamlit/secrets.toml` no .gitignore
- [ ] `ui/app.py` com sys.path correto
- [ ] Conectar ao Streamlit Cloud
- [ ] Adicionar API keys em Secrets
- [ ] Testar aplicação

### Para GitHub Pages (Documentação)
- [ ] `.github/workflows/docs.yml` criado
- [ ] README.md bem documentado
- [ ] Habilitar Pages nas settings

---

## 🔗 URLs Finais

| Recurso | URL |
|---------|-----|
| Aplicação | `https://[username]-benchmarking-llms.streamlit.app` |
| GitHub | `https://github.com/[username]/benchmarking-llms` |
| Documentação | `https://[username].github.io/benchmarking-llms` |
| Issues | `https://github.com/[username]/benchmarking-llms/issues` |

---

## 🆘 Troubleshooting

### Erro: ModuleNotFoundError
```python
# Já corrigido em ui/app.py
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
```

### Erro: Secrets não funcionando
```bash
# Criar .streamlit/secrets.toml LOCAL (não em git)
# Adicionar no .streamlit/.gitignore:
# secrets.toml

# Em production, usar Streamlit Cloud's secret manager
```

### App muito lento
- Aumentar worker dyno no Heroku/Render
- Cachear resultados
- Usar sessão do Streamlit corretamente

---

## 📖 Próximos Passos

1. **Hoje:** Push para GitHub
2. **Amanhã:** Deploy no Streamlit Cloud
3. **Depois:** Configurar documentação no GitHub Pages
4. **Adicionar:** CI/CD com GitHub Actions

---

## 💡 Recomendação Final

**Para você (estudante TCC):**
- ✅ Use **Streamlit Community Cloud** (GRÁTIS)
- ✅ Hospede documentação no **GitHub Pages** (GRÁTIS)
- ❌ Evite Netlify para Streamlit (tem limitações)

**Custo Total: R$0** 🎉

---

**Tempo de Setup:** ~10 minutos  
**Mantém-se atualizado automaticamente quando você faz push no GitHub**
