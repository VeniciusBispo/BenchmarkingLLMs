# Documentação Técnica - LLM Benchmarking Pro

**Projeto:** Sistema de Benchmarking para Extração de ATAs Departamentais  
**Instituição:** TCC (Trabalho de Conclusão de Curso)  
**Data:** 2026

---

## 📋 Índice

1. [Visão Geral do Projeto](#visão-geral)
2. [Arquitetura do Sistema](#arquitetura)
3. [Detalhamento de Cada Módulo](#módulos)
4. [app.py - Interface Principal](#app-py)
5. [main.py - Script de Execução](#main-py)
6. [Pipeline de Execução](#pipeline)
7. [Fluxo de Dados](#fluxo-de-dados)
8. [Configuração, Métricas e Como Usar](#config)

---

## 🎯 Visão Geral {#visão-geral}

O **LLM Benchmarking Pro** é uma aplicação web interativa construída com **Streamlit** que permite comparar o desempenho de múltiplos modelos de linguagem (LLMs) na tarefa de extração e processamento de informações em Atas Departamentais (ATAs).

### Objetivo Principal
Extrair automaticamente pontos de pauta, participantes e decisões de documentos PDF de atas usando diferentes provedores de LLM e comparar sua precisão, custo e latência.

### Características Principais
- ✅ Suporte a múltiplos provedores: Groq, Google Gemini, OpenAI, Maritaca
- ✅ Avaliação de qualidade com métricas de similaridade (Levenshtein, Cosseno)
- ✅ Validação de saída LaTeX
- ✅ Rastreamento de custo e latência em tempo real
- ✅ Visualizações interativas com Plotly
- ✅ Exportação de resultados em LaTeX, Excel, CSV, JSON

---

## 🏗️ Arquitetura do Sistema {#arquitetura}

```
┌─────────────────────────────────────────────────────────────────┐
│                    app.py (Interface Streamlit)                 │
│              ┌──────────────────────────────────────┐            │
│              │   Sidebar: Configuração de APIs       │            │
│              │   - Chaves de acesso                 │            │
│              │   - Seleção de modelos               │            │
│              │   - Toggle tema escuro/claro         │            │
│              └──────────────────────────────────────┘            │
│              ┌──────────────────────────────────────┐            │
│              │   Upload do PDF + Gabarito (Gold)    │            │
│              │   Botão "Iniciar Benchmarking"       │            │
│              └──────────────────────────────────────┘            │
│              ┌──────────────────────────────────────┐            │
│              │   Abas de Visualização:              │            │
│              │   - Cards de Modelos                 │            │
│              │   - Gráficos Comparativos            │            │
│              │   - Análise Radar Multidimensional   │            │
│              │   - Tabela de Resultados             │            │
│              │   - Respostas das LLMs               │            │
│              │   - Análise Detalhada & Ranking      │            │
│              └──────────────────────────────────────┘            │
└──────────────┬──────────────────────────────────────────────────┘
               │
               │ (controla)
               ▼
┌─────────────────────────────────────────────────────────────────┐
│                  Módulos do src/                                │
├─────────────────────────────────────────────────────────────────┤
│  ┌────────────────┐  ┌─────────────────┐  ┌──────────────────┐ │
│  │  orchestrator  │  │   ingestion     │  │   evaluator      │ │
│  │   (LLM Calls)  │  │ (PDF Extraction)│  │ (Similarity Calc)│ │
│  └────────────────┘  └─────────────────┘  └──────────────────┘ │
│  ┌────────────────┐  ┌─────────────────┐  ┌──────────────────┐ │
│  │  validator     │  │   renderer      │  │    config        │ │
│  │  (LaTeX Check) │  │ (Template Render)│  │ (Configuration)  │ │
│  └────────────────┘  └─────────────────┘  └──────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## 📦 Detalhamento de Cada Módulo {#módulos}

### **config.py** - Configuração Global

Define constantes e configurações do projeto:
- `DEFAULT_MODELS`: Lista de modelos pré-configurados (Groq Llama 3.3, Groq Llama 3.1, Gemini 2.5)
- `EXPERIMENT_NAME`: Nome do experimento para MLflow tracking

---

### **ingestion.py** - Extração de Texto do PDF

**Classe:** `DocumentIngestor`

**Métodos:**
- `extract_text(file_path: str) → str` - Converte PDF em Markdown via Docling
- `process_ata(file_path: str) → Dict[str, Any]` - Processa e estrutura conteúdo

**Tecnologia:** `docling.DocumentConverter` para extração robusta preservando estrutura

**Fluxo:**
1. Recebe arquivo PDF
2. Converte usando Docling (específico para documentos complexos)
3. Exporta como Markdown (mais interpretável para LLMs)
4. Retorna conteúdo estruturado com metadados

---

### **orchestrator.py** - Orquestração das Chamadas LLM

**Classe:** `LLMOrchestrator`

**Métodos Principais:**

#### `call_llm(**kwargs) → Dict[str, Any]`
- Chamada base para qualquer modelo via litellm
- Captura automaticamente:
  - Latência (usando `time.perf_counter`)
  - Tokens utilizados
  - Custo financeiro (via `completion_cost`)
- Registra tudo no MLflow

**Retorno:**
```python
{
    "status": "success",
    "content": "resposta do modelo",
    "latency": 0.5,  # segundos
    "cost": 0.0001,  # USD
    "usage": {
        "prompt_tokens": 150,
        "completion_tokens": 200,
        "total_tokens": 350
    },
    "raw_response": response_object
}
```

#### `processar_ata(texto_ata: str, model: str) → Dict[str, Any]`
- Specializada para extração de ATAs departamentais
- Contém prompt otimizado para gerar tabela estruturada
- Detecta tipo de modelo e configura credenciais corretas
- Suporta: Maritaca, Groq, Gemini, OpenAI

**System Prompt:**
"Você é um assistente especializado em extrair informações de atas departamentais..."

**Campos Solicitados:**
- Data da reunião (dd/mm/aaaa)
- Tipo da reunião
- Ordinária ou extraordinária
- Ordem (primeira, segunda, etc)
- Número do ponto
- Descrição completa conforme ATA original

---

### **evaluator.py** - Avaliação de Similaridade

**Classe:** `LLMEvaluator`

**Métodos:**

#### `calcula_levenshtein(gerado: str, gabarito: str) → Dict`
- Calcula distância de Levenshtein (edições mínimas)
- Retorna: distância absoluta + similaridade percentual (0-100%)
- Fórmula: `similaridade = (max_len - dist) / max_len * 100`

#### `calcula_cosseno(gerado: str, gabarito: str) → float`
- Similaridade de cosseno entre vetores TF-IDF
- Mede semelhança semântica (não caractere-a-caractere)
- Intervalo: 0-1

#### `run_suite(gerado: str, gabarito: str) → Dict`
- Executa todas as métricas simultaneamente
- Retorna objeto completo para benchmark

---

### **validator.py** - Validação de LaTeX

**Classe:** `LatexValidator`

**Métodos:**

#### `validate_syntax(tex_content: str) → bool`
- Usa `pylatexenc.LatexWalker` para parsing rápido
- Valida SEM compilar (performance)
- Detecta erros de sintaxe

#### `check_integrity(tex_content: str, run_id: str) → dict`
Two-stage validation:
1. **Sintaxe Rápida**: pylatexenc parsing
2. **Compilação Real**: `pdflatex` em pasta temporária

Parâmetros pdflatex:
- `-interaction=nonstopmode` - Não interrompe em erros
- `-halt-on-error` - Para no primeiro erro
- `timeout=30s` - Previne travamentos infinitos

**Saída:**
```python
{
    "status": "Success" | "Syntax Error" | "Compilation Failed",
    "details": "descrição do status",
    "returncode": int,
    "error_summary": "últimas 5 linhas do log"
}
```

---

### **renderer.py** - Renderização de Templates

**Função:** `latex_escape(text: str) → str`
- Escapa caracteres especiais: `& % $ # _ { } ~ ^ \`
- Usa regex para encontrar e substituir

**Classe:** `LatexRenderer`
- Jinja2 configurado para LaTeX
- Delimitadores customizados para evitar conflitos:
  - Blocos: `\BLOCK{ ... }`
  - Variáveis: `\VAR{ ... }`
  - Comentários: `\#{ ... }`

**Contexto de Renderização:**
```python
{
    "titulo": "TCC Benchmarking",
    "data": "2026",
    "participantes": ["LLM"],
    "decisoes": "conteúdo extraído"
}
```

---

## 💻 app.py - Interface Principal {#app-py}

Aplicação web interativa desenvolvida em Streamlit com 3 seções principais:

### 1. **Sidebar - Configuração e Entrada**

#### Tema
- Toggle Modo Escuro/Claro
- CSS dinâmico baseado na seleção

#### API Keys
- Entrada segura com `type="password"`
- Salva automaticamente em `.env`
- Suporta: Gemini, Groq, OpenAI, Maritaca
- Links diretos para obter chaves

#### Seleção de Modelos
- Multiselect de modelos disponíveis
- Carrega modelos adicionais se chaves configuradas
- Padrão: free tier testados

### 2. **Área Central - Upload e Execução**

#### Upload do PDF
- Aceita arquivos em formato PDF
- Armazena temporariamente em `temp/`

#### Gabarito (Gold Standard)
- Text area para esperado/ideal
- Referência para comparação

#### Botão de Execução
- Validações antes de executar:
  - Pelo menos 1 API configurada?
  - PDF uploaded?
  - Gabarito preenchido?
  - Modelo selecionado?

### 3. **Pipeline Assíncrono**

```python
async def run_benchmark():
    with st.status("Pipeline de Benchmarking em Execução..."):
        # Passo 1: Extração do PDF
        text_ata = ingestor.extract_text(temp_path)
        
        # Passo 2: Para cada modelo selecionado
        for model in selected_models:
            # Chamada à LLM
            response = await orchestrator.processar_ata(text_ata, model)
            
            # Cálculo de métricas
            metrics = evaluator.run_suite(extracted, gabarito_text)
            
            # Validação LaTeX
            tex = renderer.render("ata_template.tex", ctx)
            val = validator.check_integrity(tex)
            
            # Armazenar resultado
            results.append({...})
```

**Tempo Estimado:** 5-30 segundos dependendo dos modelos

### 4. **Abas de Visualização**

#### Tab 1: Cards por Modelo
- Card colorido para cada modelo
- Destaca melhor performer ⭐
- Mostra: Levenshtein, Cosseno, Custo, Latência

#### Tab 2: Gráficos Comparativos
- **Levenshtein %:** Bar chart
- **Cosseno Sim:** Bar chart
- **Custo USD:** Bar chart
- **Latência:** Bar chart
- **Scatter:** Custo vs Precisão (tamanho = latência)

#### Tab 3: Análise Radar
- 5 dimensões: Levenshtein, Cosseno, Velocidade, Economia, LaTeX
- Gauges individuais (0-100%)

#### Tab 4: Tabela de Resultados
- DataFrame interativo
- Botões: Exportar CSV, JSON

#### Tab 5: Respostas das LLMs
- **NOVO:** Exportar em LaTeX (documento completo)
- **NOVO:** Exportar em Excel (tabela formatada)
- Expanders com resposta de cada modelo

#### Tab 6: Análise Detalhada
- Ranking ordenado por Levenshtein
- Conclusão automática
- Destaques: mais barato, mais rápido, melhores métricas

---

## 🚀 main.py - Script de Execução {#main-py}

Script para execução não-interativa (programática) de benchmarks.

**Propósito:**
- Executar em background/CI-CD
- Usar dataset de ouro
- Registrar no MLflow automaticamente

**Dataset de Ouro (Exemplo):**
```python
GOLDEN_DATASET = [
    {"pdf_path": "data/ata_reuniao_01.pdf", "titulo": "Reunião de Diretoria Q1"},
    {"pdf_path": "data/ata_reuniao_02.pdf", "titulo": "Alinhamento Técnico Projeto X"}
]
```

**Fluxo:**
1. Cria pastas `data/` e `output/`
2. Para cada modelo em DEFAULT_MODELS
3. Para cada documento no GOLDEN_DATASET
4. Executa pipeline completo
5. Registra em MLflow
6. Salva resultados

---

## 🔄 Pipeline de Execução {#pipeline}

```
ENTRADA: PDF + Gabarito
    ↓
[1] INGESTION (ingestor.extract_text)
    └─→ DocumentConverter (docling)
        └─→ Markdown estruturado
    ↓
[2] LLM CALL (orchestrator.processar_ata)
    └─→ litellm.acompletion()
        ├─→ Captura latência
        ├─→ Extrai tokens
        ├─→ Calcula custo
        └─→ Registra no MLflow
    ↓
[3] EVALUATION (evaluator.run_suite)
    ├─→ Levenshtein distance
    ├─→ Cosine similarity
    └─→ Retorna todas as métricas
    ↓
[4] VALIDATION (validator.check_integrity)
    ├─→ Sintaxe LaTeX (pylatexenc)
    ├─→ Compilação (pdflatex)
    └─→ Status: Success/Failed
    ↓
[5] VISUALIZATION (app.py)
    ├─→ Cards, Gráficos, Radar
    ├─→ Tabelas, Rankings
    └─→ Exportação (LaTeX, Excel, CSV, JSON)
    ↓
SAÍDA: Dashboard completo com insights
```

---

## 📊 Fluxo de Dados {#fluxo-de-dados}

### Dados de Entrada
```python
{
    "pdf_file": UploadedFile,
    "gabarito_text": str,
    "selected_models": List[str],
    "api_keys": {
        "GEMINI_API_KEY": str,
        "GROQ_API_KEY": str,
        "OPENAI_API_KEY": str,
        "MARITACA_API_KEY": str
    }
}
```

### Processamento Interno

Após extração:
```python
{
    "raw_text": str (markdown do PDF)
}
```

Após LLM:
```python
{
    "modelo": str,
    "resposta": str,
    "latencia": float (segundos),
    "custo": float (USD),
    "tokens": {"prompt": int, "completion": int, "total": int}
}
```

Após avaliação:
```python
{
    "levenshtein_dist": int,
    "levenshtein_sim": float (0-100),
    "cosine_sim": float (0-1),
    "is_identical": bool
}
```

Após validação:
```python
{
    "status": "Success" | "Failed",
    "details": str
}
```

### Resultado Final

DataFrame com 10 colunas:
- Modelo, Provedor
- Levenshtein Sim (%), Cosseno Sim
- Custo (USD), Latencia (s)
- LaTeX Valido, Identico
- Resultado (conteúdo), Status

---

## 🔧 Configuração, Métricas e Como Usar {#config}

### Requirements
```
litellm - Interface unificada para LLMs
mlflow - Rastreamento de experimentos
python-dotenv - Gerenciamento de .env
docling - Extração de PDFs
jinja2 - Templates
pylatexenc - Parsing LaTeX
streamlit - Interface web
python-Levenshtein - Distância de Levenshtein
scikit-learn - TF-IDF e cosseno
plotly - Visualizações
openpyxl - Geração de Excel
```

### Variáveis de Ambiente (.env)
```
GEMINI_API_KEY=sk-...
GROQ_API_KEY=gsk-...
OPENAI_API_KEY=sk-...
MARITACA_API_KEY=...
```

### Métricas e KPIs

#### Qualidade
- **Levenshtein:** Edit Distance (0-100%)
- **Cosseno:** Semelhança semântica (0-1)
- **LaTeX Validity:** Compila? (Sim/Não)
- **Exact Match:** Idêntico? (Sim/Não)

#### Performance
- **Latência:** Tempo de resposta (s)
- **Custo:** Valor financeiro (USD)
- **Tokens:** Prompt, completion, total

#### Score Final (Ranking)
Prioridade: Levenshtein > Cosseno > Custo > Latência

### Como Usar

#### 1. Instalação
```bash
pip install -r requirements.txt
```

#### 2. Configurar API Keys
- Sidebar → "Configurar Provedores"
- Colar chaves
- Clique "Salvar Chaves"

#### 3. Preparar Dados
- PDF da ATA
- Texto esperado (gabarito)

#### 4. Executar
```bash
python -m streamlit run app.py
```

#### 5. Usar
- Selecionar modelos na sidebar
- Clique "Iniciar Benchmarking"
- Analisar resultados nas abas
- Baixar em LaTeX, Excel, CSV ou JSON

### Troubleshooting

| Erro | Causa | Solução |
|------|-------|---------|
| `expired_api_key` | Chave expirada | Gerar nova chave |
| `PDF not found` | Permissão negada | Verificar permissões |
| `pdflatex not found` | LaTeX não instalado | Instalar TeX Live/MiKTeX |
| `Timeout exceeded` | Modelo demorando | Aumentar timeout |
| `Module not found` | Pacote faltando | Rodar `pip install -r requirements.txt` |

---

## 📝 Resumo

O **LLM Benchmarking Pro** oferece plataforma profissional e completa para avaliar LLMs em extração de documentos. Arquitetura modular permite fácil extensão para novos provedores, métricas ou formatos.

**Próximos Passos:**
- Adicionar modelos locais (LLaMA, Mistral)
- Implementar detecção de alucinação
- Dashboard persistente com histórico
- Integração com banco de dados

---

*Documentação gerada automaticamente para o TCC - 2026*
