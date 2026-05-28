# Guia de Troubleshooting

## Problemas Comuns e Soluções

### 1. ModuleNotFoundError: No module named 'src'

**Problema**: Ao executar `streamlit run ui/app.py`, recebe erro que não encontra o módulo 'src'.

**Soluções**:

a) Execute do diretório raiz do projeto:
```bash
cd C:\Users\vinic\Desktop\ProjetoTCC\BenchmarkingLLMs
streamlit run ui/app.py
```

b) Use o script de inicialização:
```bash
python run_app.py
```

c) Configure variáveis de ambiente:
```bash
$env:PYTHONPATH = $env:PYTHONPATH + ";." + [System.IO.Path]::PathSeparator
streamlit run ui/app.py
```

### 2. Erro ao encontrar requirements.txt

**Problema**: Dependências não instaladas

**Solução**:
```bash
pip install -r requirements.txt
```

### 3. Erro com .env ou API keys

**Problema**: Variáveis de ambiente não encontradas

**Solução**:
a) Crie arquivo `.env` na raiz do projeto:
```
GEMINI_API_KEY=sua_chave_aqui
GROQ_API_KEY=sua_chave_aqui
```

b) Ou configure as variáveis de ambiente do Windows:
```bash
$env:GEMINI_API_KEY = "sua_chave_aqui"
$env:GROQ_API_KEY = "sua_chave_aqui"
```

### 4. Importação de logger falha

**Problema**: `from src.logger import logger` não funciona

**Verificar**:
- Se o arquivo `src/logger.py` existe
- Se `src/__init__.py` existe (deve estar vazio ou com imports)
- Se o PYTHONPATH está correto

**Solução**:
```bash
# Teste manual
python -c "import sys; sys.path.insert(0, '.'); from src.logger import logger; print('OK')"
```

### 5. Testes falham com ImportError

**Problema**: `pytest` não encontra módulos

**Solução**:
```bash
# Execute pytest do diretório raiz
cd C:\Users\vinic\Desktop\ProjetoTCC\BenchmarkingLLMs

# Com arquivo pytest.ini configurado, execute:
pytest tests/unit/ -v

# Ou com pythonpath explícito:
python -m pytest tests/unit/ -v
```

### 6. Streamlit não encontra dependências

**Problema**: Streamlit reclama de pacotes faltando

**Solução**:
```bash
# Reinstale no ambiente virtual correto
pip install -r requirements.txt --force-reinstall
```

### 7. Erro de permissão ao criar logs

**Problema**: Aplicação falha ao criar diretório de logs

**Solução**:
```bash
# Crie diretório manualmente
New-Item -ItemType Directory -Path "validation_logs" -Force
New-Item -ItemType Directory -Path "logs" -Force
```

## Verificação Rápida

Para verificar se tudo está funcionando:

```bash
# 1. Verifique estrutura do projeto
Get-ChildItem -Recurse | Where-Object {$_.PSIsContainer} | Select-Object FullName

# 2. Verifique imports principais
python -c "from src.logger import logger; from src.container import Container; print('✅ Imports OK')"

# 3. Execute testes
python -m pytest tests/unit/ --tb=short

# 4. Inicie aplicação
streamlit run ui/app.py
```

## Contato e Suporte

Para problemas não listados, verifique:
1. Arquivo `IMPLEMENTATION_SUMMARY.md` para arquitetura
2. Arquivo `MIGRATION_GUIDE.md` para estrutura de módulos
3. Arquivo `PHASE2_GUIDE.md` para próximas etapas
