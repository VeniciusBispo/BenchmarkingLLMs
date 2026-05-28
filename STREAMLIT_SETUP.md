# 🎯 Configuração Streamlit Community Cloud

## Opção Mais Simples (Recomendada)

### Tempo Total: ~15 minutos
### Custo: **GRÁTIS**

---

## Step 1️⃣: Preparar GitHub

```powershell
# No PowerShell (Windows)
cd c:\Users\vinic\Desktop\ProjetoTCC\BenchmarkingLLMs

# Inicializar Git (se ainda não fez)
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/SEU_USUARIO/benchmarking-llms.git
git push -u origin main
```

**Ou execute:**
```powershell
.\deploy.ps1
```

---

## Step 2️⃣: Conectar ao Streamlit Cloud

1. **Abra:** https://share.streamlit.io
2. **Clique:** "New app"
3. **Preencha:**
   - Repository: `SEU_USUARIO/benchmarking-llms`
   - Branch: `main`
   - Main file path: `ui/app.py`

4. **Clique:** "Deploy!"

Streamlit vai demorar ~2-3 minutos para fazer build e deploy.

---

## Step 3️⃣: Adicionar API Keys (Secrets)

### No Streamlit Cloud:

1. **Na página da aplicação**, clique em ⋯ (menu)
2. **Selecione:** "Settings"
3. **Escolha:** "Secrets"
4. **Cole seu `.env`:**

```
GEMINI_API_KEY = "sua_chave_aqui"
GROQ_API_KEY = "sua_chave_aqui"
```

5. **Clique:** "Save"
6. **Redeployed automático**

---

## Step 4️⃣: Obter API Keys Grátis

Se ainda não tem as chaves:

### Google Gemini (Grátis - 60 req/min)
1. Abra: https://aistudio.google.com/app/apikey
2. Clique: "Create API Key"
3. Copie e cole no Streamlit Secrets

### Groq (Grátis - 30 req/min)
1. Abra: https://console.groq.com/keys
2. Faça login
3. Copie "API Key"
4. Cole no Streamlit Secrets

---

## ✅ Pronto!

Sua aplicação estará disponível em:

```
https://[seu-usuario]-benchmarking-llms.streamlit.app
```

---

## 🔄 Atualizações Automáticas

Sempre que você fazer push no GitHub:

```bash
git push origin main
```

Streamlit detecta automaticamente e redeploy em ~2 minutos.

---

## 🆘 Troubleshooting

### Erro: "ModuleNotFoundError"
```
✅ JÁ ESTÁ CORRIGIDO em ui/app.py
sys.path.insert(0, str(project_root)) adiciona o path correto
```

### Erro: "No such file or directory: 'requirements.txt'"
```
Certifique-se de ter feito push do requirements.txt:
git add requirements.txt
git push origin main
```

### Erro: "API key not found"
```
Você adicionou no Streamlit Secrets?
Settings → Secrets → Paste seu .env
```

### Aplicação muito lenta
```
Normal para primeira execução (cold start)
Streamlit cache melhora na 2ª execução
```

---

## 📊 Monitoramento

No dashboard do Streamlit Cloud você vê:

- 📈 Usage stats
- 🚨 Error logs  
- 💰 Resource usage (sempre grátis)
- 🔄 Deployment history

---

## 🌍 Compartilhar

Uma vez deployed, compartilhe o link:

```
https://[seu-usuario]-benchmarking-llms.streamlit.app
```

Qualquer pessoa pode acessar e usar!

---

## 💡 Pro Tips

### 1. Cache de Resultados
```python
@st.cache_data
def heavy_computation():
    return result
```

### 2. Session State
```python
if 'benchmark_results' not in st.session_state:
    st.session_state.benchmark_results = None
```

### 3. Secrets Seguros
```python
api_key = st.secrets.get("GEMINI_API_KEY")
# Nunca exponha em logs
```

### 4. Limpar Cache
```python
st.cache_data.clear()
```

---

## 📞 Suporte

- Streamlit Docs: https://docs.streamlit.io
- Streamlit Community: https://discuss.streamlit.io
- GitHub Issues: https://github.com/seu-usuario/benchmarking-llms/issues

---

**Pronto para deploy!** 🚀  
Total: ~15 minutos | Custo: $0 | Uptime: 99.9%
