# 📋 Plano Completo de Melhorias - LLM Benchmarking Pro

**Data:** 27 de Maio de 2026  
**Status:** Análise Completa  
**Saúde Geral:** 6.5/10 → Meta: 9+/10

---

## 📊 Scorecard do Projeto (ANTES vs DEPOIS)

```
┌─────────────────────────────────────────────────────┐
│ MÉTRICA                  ANTES    →    DEPOIS      │
├─────────────────────────────────────────────────────┤
│ Arquitetura               6/10   →     9/10  ✓✓✓   │
│ Código                    5/10   →     8/10  ✓✓    │
│ UI/UX                     4/10   →     8/10  ✓✓✓   │
│ Documentação              7/10   →     9/10  ✓✓    │
│ Testes                    2/10   →     8/10  ✓✓✓   │
│ Segurança                 5/10   →     8/10  ✓✓    │
│ Escalabilidade            4/10   →     8/10  ✓✓✓   │
│ GitHub-Readiness          3/10   →     9/10  ✓✓✓   │
│                                                     │
│ MÉDIA GERAL               5/10   →     8.4/10 ✓✓✓  │
└─────────────────────────────────────────────────────┘
```

---

## 🎯 Sumário Executivo

### Problemas Críticos Identificados

| Prioridade | Problema | Impacto | Solução |
|-----------|----------|--------|--------|
| 🔴 CRÍTICA | `app.py` é mega-arquivo | Impossível manter | Modularizar em componentes |
| 🔴 CRÍTICA | Zero testes automatizados | Sem garantia de qualidade | Implementar pytest suite |
| 🔴 CRÍTICA | Sem persistência de dados | Impossível histórico | Banco de dados SQLite |
| 🟠 IMPORTANTE | UI confusa (6 abas) | Usuário perdido | Redesign com hierarquia clara |
| 🟠 IMPORTANTE | Código incompleto (`main.py`) | Confunde usuários | Remover ou completar |
| 🟠 IMPORTANTE | Sem logging estruturado | Cego em produção | Implementar JSON logging |
| 🟡 IMPORTANTE | Segurança inadequada | Risco de exposição | Validação + encriptação |
| 🟡 IMPORTANTE | Sem GitHub-readiness | Não pode publicar | Criar estrutura profissional |

---

## 📁 PARTE 1: REFATORAÇÃO DE CÓDIGO

### 1.1 Modularizar `app.py`

#### ❌ PROBLEMA ATUAL

```python
# app.py tem ~2000+ linhas com:
# - CSS inline (400 linhas)
# - Funções de exportação (100 linhas)
# - Lógica de benchmark (500 linhas)
# - Renderização de gráficos (300 linhas)
# - State management (100 linhas)
# - Tudo misturado!
```

#### ✅ SOLUÇÃO PROPOSTA

**Nova Estrutura:**

```
ui/
├── __init__.py
├── app.py                    # Entrada principal (50 linhas apenas!)
├── pages/
│   ├── home.py              # Dashboard
│   ├── benchmark.py         # Executar benchmark
│   ├── history.py           # Histórico de runs
│   ├── comparison.py        # Comparar benchmarks
│   └── settings.py          # Configurações
├── components/
│   ├── __init__.py
│   ├── sidebar.py           # Sidebar reutilizável
│   ├── cards.py             # Model cards
│   ├── charts.py            # Gráficos
│   ├── metrics.py           # Displays de métrica
│   ├── notifications.py     # Toasts/alerts
│   └── validators.py        # Validação visual
├── handlers/
│   ├── benchmark_handler.py # Eventos de benchmark
│   ├── upload_handler.py    # Upload eventos
│   └── api_handler.py       # API key eventos
└── styles/
    ├── theme.py             # Gerenciamento de temas
    ├── dark_theme.css       # Dark mode
    ├── light_theme.css      # Light mode
    └── custom.css           # Customizações
```

#### 📝 Código: Nova `app.py` Limpa

```python
# ui/app.py
import streamlit as st
from ui.components.sidebar import render_sidebar
from ui.pages import home, benchmark, history, comparison, settings
from ui.styles.theme import setup_theme

# Configuração básica
st.set_page_config(
    page_title="LLM Benchmarking Pro",
    layout="wide",
    page_icon="🚀",
    initial_sidebar_state="expanded"
)

# Setup tema
dark_mode = st.session_state.get("dark_mode", True)
setup_theme(dark_mode)

# Render sidebar
sidebar_selection = render_sidebar()

# Roteamento de páginas
pages = {
    "🏠 Home": home.render,
    "🚀 Novo Benchmark": benchmark.render,
    "📊 Histórico": history.render,
    "🔄 Comparação": comparison.render,
    "⚙️ Configurações": settings.render,
}

# Renderizar página selecionada
if sidebar_selection in pages:
    pages[sidebar_selection]()
else:
    st.error("Página não encontrada")
```

#### 📝 Código: `ui/components/sidebar.py`

```python
# ui/components/sidebar.py
import streamlit as st
from src.utils.validators import InputValidator
from src.logger import logger

def render_sidebar():
    """Renderiza sidebar reutilizável"""
    
    with st.sidebar:
        # Logo
        st.title("🚀 LLM Benchmarking")
        st.caption("v1.0.0 | Sistema de Benchmarking de ATAs")
        
        st.divider()
        
        # Seção 1: Configuração
        with st.expander("⚙️ Configuração", expanded=True):
            col_theme, col_info = st.columns([3, 1])
            with col_theme:
                dark_mode = st.toggle("🌓 Modo Escuro", value=True)
            st.session_state.dark_mode = dark_mode
            
            st.subheader("🔑 API Keys", divider=True)
            st.info("As chaves são salvas localmente em `.env`")
            
            # Gemini
            with st.container(border=True):
                st.markdown("[📚 Gemini (Grátis)](https://aistudio.google.com)")
                gemini_key = st.text_input("Chave Gemini", type="password", key="gemini")
                if gemini_key:
                    from src.utils.env_manager import save_key
                    save_key("GEMINI_API_KEY", gemini_key)
                    st.success("✓ Configurada")
            
            # Groq
            with st.container(border=True):
                st.markdown("[📚 Groq (Grátis)](https://console.groq.com)")
                groq_key = st.text_input("Chave Groq", type="password", key="groq")
                if groq_key:
                    from src.utils.env_manager import save_key
                    save_key("GROQ_API_KEY", groq_key)
                    st.success("✓ Configurada")
        
        st.divider()
        
        # Seção 2: Benchmark Setup
        with st.expander("🎯 Setup de Benchmark", expanded=True):
            st.subheader("Selecionar Modelos")
            
            from src.config import AVAILABLE_MODELS, get_available_models
            models = get_available_models()
            
            selected_models = st.multiselect(
                "Modelos para Testar",
                models,
                default=models[:3],
                help="Mínimo 1 modelo"
            )
            
            st.divider()
            
            st.subheader("Arquivo & Gabarito")
            uploaded_pdf = st.file_uploader(
                "📄 Upload da ATA (PDF)",
                type="pdf",
                help="Máximo 10MB"
            )
            
            gabarito_text = st.text_area(
                "📝 Gabarito (Esperado)",
                height=120,
                placeholder="Cole aqui o texto esperado...",
                help="Mínimo 10 caracteres"
            )
        
        st.divider()
        
        # Seção 3: Status & Ação
        from src.utils.env_manager import get_configured_apis
        apis_ok = len(get_configured_apis())
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric("APIs", f"{apis_ok}/2", delta="✓" if apis_ok > 0 else "✗")
        with col2:
            st.metric("Modelos", len(selected_models) if selected_models else 0)
        
        st.divider()
        
        # Validação e Botão
        validation_ok, validation_msg = _validate_inputs(
            uploaded_pdf, gabarito_text, selected_models, apis_ok
        )
        
        if st.button(
            "🚀 Iniciar Benchmarking",
            use_container_width=True,
            disabled=not validation_ok,
            type="primary"
        ):
            st.session_state.start_benchmark = True
            st.session_state.benchmark_data = {
                "pdf": uploaded_pdf,
                "gabarito": gabarito_text,
                "models": selected_models
            }
        
        if not validation_ok:
            st.caption(f"⚠️ {validation_msg}")
        
        st.divider()
        
        # Footer
        st.caption("Desenvolvido com ❤️ para TCC")
        st.caption("[GitHub](https://github.com) • [Docs](https://docs)")
    
    # Retorna seleção de página
    return st.session_state.get("current_page", "🏠 Home")

def _validate_inputs(pdf, gabarito, models, apis_ok):
    """Valida inputs com mensagens claras"""
    
    if apis_ok == 0:
        return False, "Configure pelo menos uma API"
    
    if not models:
        return False, "Selecione pelo menos um modelo"
    
    if not pdf:
        return False, "Upload do PDF obrigatório"
    
    if not gabarito or len(gabarito) < 10:
        return False, "Gabarito muito curto (mín. 10 chars)"
    
    return True, "Tudo pronto!"
```

---

### 1.2 Criar Service Layer

#### 📝 Código: `src/services/benchmark_service.py`

```python
# src/services/benchmark_service.py
"""
Serviço principal de benchmarking.
Orquestra todo o pipeline de forma independente da UI.
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass

from src.core.orchestrator import orchestrator
from src.core.ingestion import ingestor
from src.core.evaluator import evaluator
from src.core.validator import validator
from src.core.renderer import renderer
from src.models.benchmark import BenchmarkResult, ModelResult
from src.database.db import BenchmarkDatabase
from src.exceptions import BenchmarkingException, ValidationError
from src.logger import logger

class BenchmarkService:
    """
    Serviço de benchmarking.
    
    Responsabilidades:
    - Orquestração do pipeline
    - Validação de inputs
    - Tratamento de erros
    - Persistência de resultados
    """
    
    def __init__(self, db: Optional[BenchmarkDatabase] = None):
        self.db = db or BenchmarkDatabase()
        self.logger = logger.getChild("BenchmarkService")
    
    async def run_benchmark(
        self,
        pdf_path: str,
        gabarito: str,
        models: List[str],
        template: str = "ata_formal",
        max_concurrent: int = 3
    ) -> BenchmarkResult:
        """
        Executa benchmark completo.
        
        Args:
            pdf_path: Caminho do PDF
            gabarito: Texto de referência
            models: Lista de modelos
            template: Template LaTeX
            max_concurrent: Máximo de requisições simultâneas
        
        Returns:
            BenchmarkResult com todos os dados
        
        Raises:
            ValidationError: Se inputs inválidos
            BenchmarkingException: Se falha no processamento
        """
        
        self.logger.info(
            "Starting benchmark",
            extra={
                "pdf": pdf_path,
                "models_count": len(models),
                "max_concurrent": max_concurrent
            }
        )
        
        try:
            # 1. Validar inputs
            self._validate_inputs(pdf_path, gabarito, models)
            
            # 2. Extrair texto do PDF (com cache)
            self.logger.info(f"Extracting text from {pdf_path}")
            text_ata = ingestor.extract_text(pdf_path)
            
            # 3. Processar modelos em paralelo
            self.logger.info(f"Processing {len(models)} models")
            results = await self._process_models_parallel(
                text_ata, gabarito, models, template, max_concurrent
            )
            
            # 4. Criar resultado final
            run_id = self._generate_run_id()
            benchmark = BenchmarkResult(
                run_id=run_id,
                pdf_name=pdf_path.split("/")[-1],
                models=results,
                timestamp=datetime.now(),
                template=template
            )
            
            # 5. Salvar no banco
            if self.db:
                self.db.save_benchmark(benchmark)
                self.logger.info(f"Benchmark saved with run_id={run_id}")
            
            return benchmark
        
        except ValidationError as e:
            self.logger.warning(f"Validation error: {e}")
            raise
        except Exception as e:
            self.logger.exception(f"Benchmark failed: {e}")
            raise BenchmarkingException(f"Benchmark failed: {e}")
    
    async def _process_models_parallel(
        self,
        text_ata: str,
        gabarito: str,
        models: List[str],
        template: str,
        max_concurrent: int
    ) -> List[ModelResult]:
        """Processa múltiplos modelos em paralelo"""
        
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def _process_with_limit(model):
            async with semaphore:
                try:
                    return await self._process_model(
                        text_ata, gabarito, model, template
                    )
                except Exception as e:
                    self.logger.error(f"Error processing {model}: {e}", exc_info=True)
                    return ModelResult.from_error(model, str(e))
        
        tasks = [_process_with_limit(model) for model in models]
        results = await asyncio.gather(*tasks)
        
        return results
    
    async def _process_model(
        self,
        text_ata: str,
        gabarito: str,
        model: str,
        template: str
    ) -> ModelResult:
        """Processa um modelo individual"""
        
        self.logger.info(f"Processing model: {model}")
        
        try:
            # 1. Chamada ao LLM
            llm_response = await orchestrator.processar_ata(text_ata, model)
            
            if llm_response["status"] == "error":
                return ModelResult.from_error(model, llm_response["error"])
            
            extracted_content = llm_response["content"]
            
            # 2. Calcular métricas
            metrics = evaluator.run_suite(extracted_content, gabarito)
            
            # 3. Validar LaTeX
            context = {
                "titulo": "Benchmarking ATA",
                "data": datetime.now().strftime("%d/%m/%Y"),
                "decisoes": extracted_content
            }
            latex_content = renderer.render(f"{template}.tex", context)
            validation = validator.check_integrity(latex_content)
            
            # 4. Montar resultado
            return ModelResult(
                model=model,
                provider=model.split("/")[0].upper(),
                content=extracted_content,
                metrics=metrics,
                cost=llm_response.get("cost", 0.0),
                latency=llm_response.get("latency", 0.0),
                latex_valid=validation["status"] == "Success",
                latex_errors=validation.get("error_summary", "")
            )
        
        except Exception as e:
            self.logger.error(f"Model processing failed: {e}", exc_info=True)
            return ModelResult.from_error(model, str(e))
    
    def _validate_inputs(self, pdf_path: str, gabarito: str, models: List[str]):
        """Valida inputs"""
        from src.utils.validators import InputValidator
        
        # Validar PDF
        valid, msg = InputValidator.validate_pdf(pdf_path)
        if not valid:
            raise ValidationError(f"PDF validation failed: {msg}")
        
        # Validar gabarito
        valid, msg = InputValidator.validate_gabarito(gabarito)
        if not valid:
            raise ValidationError(f"Gabarito validation failed: {msg}")
        
        # Validar modelos
        valid, msg = InputValidator.validate_models(models)
        if not valid:
            raise ValidationError(f"Models validation failed: {msg}")
    
    @staticmethod
    def _generate_run_id() -> str:
        """Gera ID único para run"""
        return f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
```

---

### 1.3 Criar Data Models Tipados

#### 📝 Código: `src/models/benchmark.py`

```python
# src/models/benchmark.py
"""
Data models para benchmark com type hints completos.
"""

from typing import TypedDict, List, Dict, Optional
from dataclasses import dataclass, asdict, field
from datetime import datetime

class MetricsDict(TypedDict):
    """Métricas de similaridade"""
    levenshtein_dist: int
    levenshtein_sim: float      # 0-100
    cosine_sim: float           # 0-1
    is_identical: bool

@dataclass
class ModelResult:
    """Resultado de um modelo individual"""
    
    model: str
    provider: str
    content: str
    metrics: MetricsDict
    cost: float                 # USD
    latency: float             # segundos
    latex_valid: bool
    latex_errors: str = ""
    status: str = "success"
    
    @property
    def similarity_score(self) -> float:
        """Score ponderado: 60% Levenshtein + 40% Cosseno"""
        lev_weight = self.metrics['levenshtein_sim'] * 0.6
        cos_weight = self.metrics['cosine_sim'] * 100 * 0.4
        return lev_weight + cos_weight
    
    def to_dict(self) -> Dict:
        """Converte para dicionário"""
        return asdict(self)
    
    @classmethod
    def from_error(cls, model: str, error: str) -> 'ModelResult':
        """Factory para resultado com erro"""
        return cls(
            model=model,
            provider=model.split("/")[0].upper(),
            content="",
            metrics={
                'levenshtein_dist': 0,
                'levenshtein_sim': 0.0,
                'cosine_sim': 0.0,
                'is_identical': False
            },
            cost=0.0,
            latency=0.0,
            latex_valid=False,
            latex_errors=error,
            status="error"
        )

@dataclass
class BenchmarkResult:
    """Resultado completo de um benchmark"""
    
    run_id: str
    pdf_name: str
    models: List[ModelResult]
    timestamp: datetime
    template: str = "ata_formal"
    
    @property
    def best_model(self) -> Optional[ModelResult]:
        """Retorna modelo com melhor score"""
        successful = [m for m in self.models if m.status == "success"]
        return max(successful, key=lambda x: x.similarity_score) if successful else None
    
    @property
    def cheapest_model(self) -> Optional[ModelResult]:
        """Retorna modelo mais barato"""
        successful = [m for m in self.models if m.status == "success"]
        return min(successful, key=lambda x: x.cost) if successful else None
    
    @property
    def fastest_model(self) -> Optional[ModelResult]:
        """Retorna modelo mais rápido"""
        successful = [m for m in self.models if m.status == "success"]
        return min(successful, key=lambda x: x.latency) if successful else None
    
    def to_dataframe(self):
        """Converte para DataFrame"""
        import pandas as pd
        
        data = []
        for model in self.models:
            row = {
                'Modelo': model.model,
                'Provedor': model.provider,
                'Levenshtein Sim (%)': round(model.metrics['levenshtein_sim'], 2),
                'Cosseno Sim': round(model.metrics['cosine_sim'], 3),
                'Custo (USD)': round(model.cost, 6),
                'Latencia (s)': round(model.latency, 2),
                'LaTeX Valido': "Sim" if model.latex_valid else "Não",
                'Status': model.status,
                'Resultado': model.content[:100] + "..." if model.content else ""
            }
            data.append(row)
        
        return pd.DataFrame(data)
    
    def to_dict(self) -> Dict:
        """Converte para dicionário"""
        return {
            'run_id': self.run_id,
            'pdf_name': self.pdf_name,
            'timestamp': self.timestamp.isoformat(),
            'template': self.template,
            'models': [m.to_dict() for m in self.models]
        }
```

---

### 1.4 Dependency Injection Container

#### 📝 Código: `src/container.py`

```python
# src/container.py
"""
Service Container para Injeção de Dependências.
Padrão Singleton para gerenciar instâncias.
"""

from typing import Optional
from src.core.orchestrator import LLMOrchestrator
from src.core.ingestion import DocumentIngestor
from src.core.evaluator import LLMEvaluator
from src.core.validator import LatexValidator
from src.core.renderer import LatexRenderer
from src.database.db import BenchmarkDatabase
from src.services.benchmark_service import BenchmarkService
from src.services.export_service import ExportService

class Container:
    """
    Injetor de Dependências.
    
    Uso:
        container = Container.get_instance()
        service = container.benchmark_service
    """
    
    _instance: Optional['Container'] = None
    
    def __init__(self):
        self._orchestrator: Optional[LLMOrchestrator] = None
        self._ingestor: Optional[DocumentIngestor] = None
        self._evaluator: Optional[LLMEvaluator] = None
        self._validator: Optional[LatexValidator] = None
        self._renderer: Optional[LatexRenderer] = None
        self._db: Optional[BenchmarkDatabase] = None
        self._benchmark_service: Optional[BenchmarkService] = None
        self._export_service: Optional[ExportService] = None
    
    @classmethod
    def get_instance(cls) -> 'Container':
        """Retorna instância singleton"""
        if cls._instance is None:
            cls._instance = Container()
        return cls._instance
    
    @property
    def orchestrator(self) -> LLMOrchestrator:
        if self._orchestrator is None:
            self._orchestrator = LLMOrchestrator()
        return self._orchestrator
    
    @property
    def ingestor(self) -> DocumentIngestor:
        if self._ingestor is None:
            self._ingestor = DocumentIngestor()
        return self._ingestor
    
    @property
    def evaluator(self) -> LLMEvaluator:
        if self._evaluator is None:
            self._evaluator = LLMEvaluator()
        return self._evaluator
    
    @property
    def validator(self) -> LatexValidator:
        if self._validator is None:
            self._validator = LatexValidator()
        return self._validator
    
    @property
    def renderer(self) -> LatexRenderer:
        if self._renderer is None:
            self._renderer = LatexRenderer()
        return self._renderer
    
    @property
    def database(self) -> BenchmarkDatabase:
        if self._db is None:
            self._db = BenchmarkDatabase()
        return self._db
    
    @property
    def benchmark_service(self) -> BenchmarkService:
        if self._benchmark_service is None:
            self._benchmark_service = BenchmarkService(self.database)
        return self._benchmark_service
    
    @property
    def export_service(self) -> ExportService:
        if self._export_service is None:
            self._export_service = ExportService()
        return self._export_service
    
    def reset(self):
        """Reseta todas as instâncias (para testes)"""
        self._orchestrator = None
        self._ingestor = None
        self._evaluator = None
        self._validator = None
        self._renderer = None
        self._db = None
        self._benchmark_service = None
        self._export_service = None
```

---

## 🎨 PARTE 2: MELHORIAS DE UI/UX

### 2.1 Redesign de Sidebar

**Antes:** Desordenada, poluída, muita informação misturada.

**Depois:** Estruturada, clara, seções bem definidas.

```python
# Implementar em ui/components/sidebar.py (código acima)
```

---

### 2.2 Reorganizar Abas de Visualização

#### ❌ ANTES (6 abas confusas)

```
1. Cards - Visual poluído
2. Gráficos - 5 gráficos densos
3. Radar - Bom mas secundário
4. Tabela - Útil mas bruto
5. Respostas - Importante mas ao final
6. Análise - Deveria ser 1º
```

#### ✅ DEPOIS (3 seções lógicas)

```python
# ui/pages/benchmark.py
import streamlit as st
import pandas as pd
from src.services.export_service import ExportService
from ui.components.charts import render_charts
from ui.components.cards import render_cards

def render():
    """Página principal de benchmark"""
    
    # Verificar se há resultados
    if "benchmark_results" not in st.session_state:
        st.info("Nenhum benchmark executado ainda. Clique em 'Iniciar' na sidebar.")
        return
    
    result = st.session_state.benchmark_results
    df = result.to_dataframe()
    
    # SEÇÃO 1: VISÃO GERAL (Dashboard)
    st.markdown("## 📊 Visão Geral")
    
    if result.best_model:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric(
                "Melhor Modelo",
                result.best_model.model.split("/")[-1],
                f"{result.best_model.similarity_score:.1f}%"
            )
        with col2:
            st.metric(
                "Mais Econômico",
                result.cheapest_model.model.split("/")[-1] if result.cheapest_model else "N/A",
                f"${result.cheapest_model.cost:.6f}" if result.cheapest_model else "N/A"
            )
        with col3:
            st.metric(
                "Mais Rápido",
                result.fastest_model.model.split("/")[-1] if result.fastest_model else "N/A",
                f"{result.fastest_model.latency:.2f}s" if result.fastest_model else "N/A"
            )
        with col4:
            st.metric(
                "Modelos Testados",
                len([m for m in result.models if m.status == "success"]),
                f"de {len(result.models)}"
            )
    
    st.divider()
    
    # SEÇÃO 2: COMPARAÇÃO DETALHADA
    st.markdown("## 📈 Comparação Detalhada")
    
    tab_lev, tab_cos, tab_cost, tab_lat, tab_radar = st.tabs([
        "Levenshtein", "Cosseno", "Custo", "Latência", "Multidimensional"
    ])
    
    with tab_lev:
        render_charts.render_levenshtein(result)
    
    with tab_cos:
        render_charts.render_cosine(result)
    
    with tab_cost:
        render_charts.render_cost(result)
    
    with tab_lat:
        render_charts.render_latency(result)
    
    with tab_radar:
        render_charts.render_radar(result)
    
    st.divider()
    
    # SEÇÃO 3: RESPOSTAS DOS MODELOS
    st.markdown("## 💬 Respostas dos Modelos")
    
    # Tabs das respostas
    response_tabs = st.tabs([m.model.split("/")[-1] for m in result.models])
    
    for i, (tab, model) in enumerate(zip(response_tabs, result.models)):
        with tab:
            st.metric("Score", f"{model.similarity_score:.1f}%")
            st.metric("Custo", f"${model.cost:.6f}")
            st.metric("LaTeX Válido", "✓ Sim" if model.latex_valid else "✗ Não")
            
            with st.expander("📄 Ver resposta completa"):
                st.markdown(model.content if model.content else "Nenhuma resposta")
    
    st.divider()
    
    # SEÇÃO 4: EXPORTAÇÕES
    st.markdown("## 💾 Exportar Resultados")
    
    col1, col2, col3, col4 = st.columns(4)
    
    export_service = ExportService()
    
    with col1:
        csv = df.to_csv(index=False)
        st.download_button(
            "📊 CSV",
            csv,
            "benchmark_results.csv",
            "text/csv"
        )
    
    with col2:
        json_str = df.to_json(orient="records", indent=2)
        st.download_button(
            "📄 JSON",
            json_str,
            "benchmark_results.json",
            "application/json"
        )
    
    with col3:
        excel_data = export_service.export_excel(result)
        st.download_button(
            "📊 Excel",
            excel_data,
            "benchmark_results.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    
    with col4:
        latex_data = export_service.export_latex(result)
        st.download_button(
            "📄 LaTeX",
            latex_data,
            "benchmark_results.tex",
            "text/plain"
        )
    
    # SEÇÃO 5: RANKING FINAL
    st.markdown("## 🏆 Ranking Final")
    
    ranking = df[df["Status"] == "success"].sort_values(
        "Levenshtein Sim (%)",
        ascending=False
    ).reset_index(drop=True)
    ranking.index = ranking.index + 1
    ranking.index.name = "Posição"
    
    st.dataframe(ranking, use_container_width=True)
```

---

### 2.3 Novo Sistema de Cards

#### ✅ Código: `ui/components/cards.py`

```python
# ui/components/cards.py
"""
Cards reutilizáveis para exibir informações.
"""

import streamlit as st
from src.models.benchmark import ModelResult

def render_model_card(model: ModelResult, is_best: bool = False):
    """
    Renderiza card de modelo.
    
    Args:
        model: Resultado do modelo
        is_best: Se é o melhor modelo
    """
    
    # Cores baseadas no status
    if model.status == "error":
        color = "#dc2626"  # Vermelho
        emoji = "❌"
    else:
        score = model.similarity_score
        if score >= 80:
            color = "#10b981"  # Verde
            emoji = "✅"
        elif score >= 60:
            color = "#f59e0b"  # Laranja
            emoji = "⚠️"
        else:
            color = "#ef4444"  # Vermelho
            emoji = "❌"
    
    # HTML do card
    card_html = f"""
    <div style="
        background: linear-gradient(135deg, {color}22, {color}08);
        border: 2px solid {color}44;
        border-radius: 12px;
        padding: 20px;
        text-align: left;
        position: relative;
    ">
        <!-- Header -->
        <div style="display: flex; justify-content: space-between; align-items: start; margin-bottom: 12px;">
            <div>
                <h3 style="margin: 0; color: {color}; font-size: 1.2rem;">
                    {emoji} {model.model.split("/")[-1]}
                </h3>
                <p style="margin: 4px 0; color: #888; font-size: 0.9rem;">
                    {model.provider}
                </p>
            </div>
            {"<span style='background: #fbbf24; color: #000; padding: 4px 8px; border-radius: 20px; font-weight: bold;'>🏆 MELHOR</span>" if is_best else ""}
        </div>
        
        <!-- Score Principal -->
        <div style="
            background: {color}11;
            padding: 12px;
            border-radius: 8px;
            margin-bottom: 12px;
            text-align: center;
        ">
            <p style="margin: 0; color: #888; font-size: 0.85rem;">Similaridade</p>
            <h1 style="margin: 4px 0; color: {color}; font-size: 2.5rem;">
                {model.similarity_score:.1f}%
            </h1>
        </div>
        
        <!-- Métricas -->
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px;">
            <div>
                <p style="margin: 0; color: #888; font-size: 0.8rem;">Cosseno</p>
                <p style="margin: 0; color: {color}; font-weight: bold;">
                    {model.metrics['cosine_sim']:.3f}
                </p>
            </div>
            <div>
                <p style="margin: 0; color: #888; font-size: 0.8rem;">Levenshtein</p>
                <p style="margin: 0; color: {color}; font-weight: bold;">
                    {model.metrics['levenshtein_sim']:.1f}%
                </p>
            </div>
            <div>
                <p style="margin: 0; color: #888; font-size: 0.8rem;">Custo</p>
                <p style="margin: 0; color: {color}; font-weight: bold;">
                    ${model.cost:.6f}
                </p>
            </div>
            <div>
                <p style="margin: 0; color: #888; font-size: 0.8rem;">Latência</p>
                <p style="margin: 0; color: {color}; font-weight: bold;">
                    {model.latency:.2f}s
                </p>
            </div>
        </div>
        
        <!-- LaTeX Status -->
        <div style="
            background: {'#dcfce7' if model.latex_valid else '#fee2e2'};
            color: {'#166534' if model.latex_valid else '#991b1b'};
            padding: 8px;
            border-radius: 6px;
            font-size: 0.85rem;
            text-align: center;
        ">
            {'✓ LaTeX Válido' if model.latex_valid else '✗ LaTeX Inválido'}
        </div>
    </div>
    """
    
    st.markdown(card_html, unsafe_allow_html=True)
```

---

## 📚 PARTE 3: SEGURANÇA E VALIDAÇÃO

### 3.1 Input Validation

#### 📝 Código: `src/utils/validators.py`

```python
# src/utils/validators.py
"""
Validação robusta de inputs.
"""

import os
from pathlib import Path
from typing import Tuple

class InputValidator:
    """Validador de inputs do sistema"""
    
    MAX_FILE_SIZE_MB = 10
    MIN_GABARITO_LENGTH = 10
    MAX_GABARITO_LENGTH = 100000
    
    VALID_MODELS = [
        "groq/llama-3.3-70b-versatile",
        "groq/llama-3.1-8b-instant",
        "gemini/gemini-2.5-flash",
        "openai/gpt-4o-mini",
        "maritaca/sabia-3"
    ]
    
    @staticmethod
    def validate_pdf(file_path: str) -> Tuple[bool, str]:
        """
        Valida arquivo PDF.
        
        Verifica:
        - Existência
        - Tamanho
        - MIME type
        - Permissões
        """
        
        try:
            path = Path(file_path)
            
            # Existe?
            if not path.exists():
                return False, f"Arquivo não encontrado: {file_path}"
            
            # É arquivo?
            if not path.is_file():
                return False, f"Não é um arquivo: {file_path}"
            
            # Tamanho?
            size_mb = path.stat().st_size / (1024 * 1024)
            if size_mb > InputValidator.MAX_FILE_SIZE_MB:
                return False, f"Arquivo muito grande: {size_mb:.1f}MB (máx: {InputValidator.MAX_FILE_SIZE_MB}MB)"
            
            # Extensão?
            if path.suffix.lower() != '.pdf':
                return False, f"Extensão inválida: {path.suffix}"
            
            # Permissões?
            if not os.access(file_path, os.R_OK):
                return False, "Sem permissão para ler arquivo"
            
            return True, "OK"
        
        except Exception as e:
            return False, f"Erro ao validar PDF: {str(e)}"
    
    @staticmethod
    def validate_gabarito(text: str) -> Tuple[bool, str]:
        """Valida gabarito"""
        
        if not text:
            return False, "Gabarito não pode estar vazio"
        
        if len(text) < InputValidator.MIN_GABARITO_LENGTH:
            return False, f"Gabarito muito curto (mín: {InputValidator.MIN_GABARITO_LENGTH} chars)"
        
        if len(text) > InputValidator.MAX_GABARITO_LENGTH:
            return False, f"Gabarito muito longo (máx: {InputValidator.MAX_GABARITO_LENGTH} chars)"
        
        return True, "OK"
    
    @staticmethod
    def validate_models(models: list) -> Tuple[bool, str]:
        """Valida lista de modelos"""
        
        if not models:
            return False, "Selecione pelo menos um modelo"
        
        if not isinstance(models, list):
            return False, "Modelos deve ser uma lista"
        
        for model in models:
            if model not in InputValidator.VALID_MODELS:
                return False, f"Modelo inválido: {model}"
        
        return True, "OK"
    
    @staticmethod
    def validate_api_key(key: str) -> Tuple[bool, str]:
        """Valida chave de API"""
        
        if not key or not key.strip():
            return False, "Chave de API não pode estar vazia"
        
        if len(key) < 10:
            return False, "Chave de API muito curta"
        
        if len(key) > 1000:
            return False, "Chave de API muito longa"
        
        # Não deve conter espaços
        if ' ' in key:
            return False, "Chave de API não pode conter espaços"
        
        return True, "OK"
```

---

### 3.2 Environment Manager Seguro

#### 📝 Código: `src/utils/env_manager.py`

```python
# src/utils/env_manager.py
"""
Gerenciamento seguro de variáveis de ambiente.
"""

import os
from pathlib import Path
from typing import Dict, List, Optional
from dotenv import load_dotenv, set_key
import logging

logger = logging.getLogger(__name__)

class EnvManager:
    """Gerenciador de variáveis de ambiente"""
    
    ENV_PATH = Path(".env")
    SENSITIVE_KEYS = {
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "MARITACA_API_KEY"
    }
    
    @classmethod
    def load(cls):
        """Carrega variáveis de .env"""
        load_dotenv(dotenv_path=cls.ENV_PATH, override=True)
    
    @classmethod
    def get(cls, key: str, default: Optional[str] = None) -> Optional[str]:
        """
        Obtém valor de variável de ambiente.
        
        Nunca expõe chaves sensíveis em logs.
        """
        value = os.getenv(key, default)
        
        if value and key in cls.SENSITIVE_KEYS:
            logger.debug(f"Retrieved sensitive key: {key}")
        else:
            logger.debug(f"Retrieved key: {key}={value}")
        
        return value
    
    @classmethod
    def set(cls, key: str, value: str) -> bool:
        """
        Salva variável de ambiente de forma segura.
        
        - Valida o valor
        - Salva em .env
        - Atualiza session
        """
        
        if not key or not value:
            logger.warning(f"Cannot set empty key/value: {key}")
            return False
        
        try:
            # Limpa valor
            clean_value = value.strip().replace('"', '').replace("'", "")
            
            # Salva em memória
            os.environ[key] = clean_value
            
            # Salva em arquivo
            set_key(str(cls.ENV_PATH), key, clean_value)
            
            if key in cls.SENSITIVE_KEYS:
                logger.info(f"Updated sensitive key: {key}")
            else:
                logger.info(f"Updated key: {key}={clean_value}")
            
            return True
        
        except Exception as e:
            logger.error(f"Failed to set key {key}: {e}")
            return False
    
    @classmethod
    def get_configured_apis(cls) -> Dict[str, bool]:
        """Retorna quais APIs estão configuradas"""
        return {
            "gemini": bool(cls.get("GEMINI_API_KEY")),
            "groq": bool(cls.get("GROQ_API_KEY")),
            "openai": bool(cls.get("OPENAI_API_KEY")),
            "maritaca": bool(cls.get("MARITACA_API_KEY"))
        }
    
    @classmethod
    def get_configured_count(cls) -> int:
        """Retorna número de APIs configuradas"""
        return sum(1 for v in cls.get_configured_apis().values() if v)

# Instância global
env_manager = EnvManager()
```

---

## 🧪 PARTE 4: LOGGING ESTRUTURADO

### 4.1 Setup de Logging Profissional

#### 📝 Código: `src/logger.py`

```python
# src/logger.py
"""
Setup de logging estruturado em JSON.
"""

import logging
import json
from datetime import datetime
from pathlib import Path
from pythonjsonlogger import jsonlogger
from typing import Optional

class StructuredLogger:
    """Logger estruturado com suporte a JSON"""
    
    def __init__(
        self,
        log_dir: str = "logs",
        log_level: str = "INFO",
        json_format: bool = True
    ):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        self.logger = logging.getLogger("benchmarking_llms")
        self.logger.setLevel(getattr(logging, log_level))
        
        # Remove handlers existentes
        self.logger.handlers = []
        
        # Formatter
        if json_format:
            formatter = jsonlogger.JsonFormatter(
                '%(timestamp)s %(level)s %(name)s %(message)s %(exc_info)s'
            )
        else:
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
        
        # File handler
        fh = logging.FileHandler(
            self.log_dir / "benchmarking.log",
            encoding='utf-8'
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(formatter)
        self.logger.addHandler(fh)
        
        # Console handler (apenas WARNING+)
        ch = logging.StreamHandler()
        ch.setLevel(logging.WARNING)
        ch.setFormatter(formatter)
        self.logger.addHandler(ch)
    
    def info(self, message: str, extra: dict = None):
        """Log de informação"""
        self.logger.info(
            message,
            extra={**self._base_extra(), **(extra or {})}
        )
    
    def warning(self, message: str, extra: dict = None):
        """Log de aviso"""
        self.logger.warning(
            message,
            extra={**self._base_extra(), **(extra or {})}
        )
    
    def error(self, message: str, extra: dict = None, exc_info: bool = False):
        """Log de erro"""
        self.logger.error(
            message,
            extra={**self._base_extra(), **(extra or {})},
            exc_info=exc_info
        )
    
    def exception(self, message: str, extra: dict = None):
        """Log de exceção"""
        self.logger.exception(
            message,
            extra={**self._base_extra(), **(extra or {})}
        )
    
    def debug(self, message: str, extra: dict = None):
        """Log de debug"""
        self.logger.debug(
            message,
            extra={**self._base_extra(), **(extra or {})}
        )
    
    def getChild(self, name: str):
        """Cria logger filho"""
        return self.logger.getChild(name)
    
    @staticmethod
    def _base_extra() -> dict:
        """Extra fields padrão"""
        return {
            "timestamp": datetime.now().isoformat(),
            "service": "benchmarking_llms"
        }

# Instância global
logger = StructuredLogger()
```

---

### 4.2 Uso de Logging

```python
# Em qualquer módulo
from src.logger import logger

logger.info("Benchmark iniciado", extra={
    "user_id": "abc123",
    "pdf_name": "ata_2026.pdf",
    "models": ["groq", "gemini"]
})

logger.error("Falha ao processar modelo", extra={
    "model": "gemini/gemini-2.5-flash",
    "error_type": "APIError"
}, exc_info=True)
```

---

## 📦 PARTE 5: TESTES AUTOMATIZADOS

### 5.1 Estrutura de Testes

```
tests/
├── __init__.py
├── conftest.py                      # Fixtures globais
├── unit/
│   ├── test_evaluator.py
│   ├── test_validator.py
│   ├── test_ingestion.py
│   └── test_renderer.py
├── integration/
│   ├── test_pipeline.py
│   └── test_export.py
└── fixtures/
    ├── sample_ata.pdf
    └── golden_data.json
```

### 5.2 Exemplo de Testes

#### 📝 Código: `tests/conftest.py`

```python
# tests/conftest.py
"""
Fixtures globais para testes.
"""

import pytest
from pathlib import Path
from src.container import Container

@pytest.fixture
def container():
    """Fornece container com mocks"""
    container = Container.get_instance()
    yield container
    container.reset()

@pytest.fixture
def sample_pdf():
    """Retorna caminho do PDF de exemplo"""
    return str(Path(__file__).parent / "fixtures" / "sample_ata.pdf")

@pytest.fixture
def sample_gabarito():
    """Retorna gabarito de exemplo"""
    return "Data: 15/05/2026. Participantes: João, Maria. Decisão: Aprovado."

@pytest.fixture
def sample_models():
    """Retorna lista de modelos"""
    return [
        "groq/llama-3.3-70b-versatile",
        "gemini/gemini-2.5-flash"
    ]
```

#### 📝 Código: `tests/unit/test_evaluator.py`

```python
# tests/unit/test_evaluator.py
"""
Testes unitários para evaluator.
"""

import pytest
from src.core.evaluator import LLMEvaluator

class TestLevenshtein:
    """Testes para cálculo de Levenshtein"""
    
    def setup_method(self):
        self.evaluator = LLMEvaluator()
    
    def test_identical_strings(self):
        """Strings idênticas devem ter 100% de similaridade"""
        result = self.evaluator.calcula_levenshtein("test", "test")
        assert result['similaridade_percentual'] == 100.0
        assert result['distancia'] == 0
    
    def test_empty_strings(self):
        """Strings vazias devem ter 100% de similaridade"""
        result = self.evaluator.calcula_levenshtein("", "")
        assert result['similaridade_percentual'] == 100.0
    
    def test_one_char_difference(self):
        """Uma diferença em 4 caracteres = 75%"""
        result = self.evaluator.calcula_levenshtein("test", "best")
        assert result['distancia'] == 1
        assert result['similaridade_percentual'] == 75.0
    
    def test_completely_different(self):
        """Strings completamente diferentes"""
        result = self.evaluator.calcula_levenshtein("abc", "xyz")
        assert result['distancia'] == 3
        assert result['similaridade_percentual'] == 0.0

class TestCosine:
    """Testes para similaridade de cosseno"""
    
    def setup_method(self):
        self.evaluator = LLMEvaluator()
    
    def test_identical_strings(self):
        """Strings idênticas devem ter similaridade 1.0"""
        result = self.evaluator.calcula_cosseno("test word", "test word")
        assert result == 1.0
    
    def test_empty_string(self):
        """String vazia deve retornar 0.0"""
        result = self.evaluator.calcula_cosseno("", "test")
        assert result == 0.0
    
    def test_similar_text(self):
        """Textos similares devem ter score alto"""
        result = self.evaluator.calcula_cosseno(
            "python programming language",
            "python is a programming language"
        )
        assert result > 0.7

class TestRunSuite:
    """Testes para suite completa de métricas"""
    
    def setup_method(self):
        self.evaluator = LLMEvaluator()
    
    def test_run_suite_structure(self):
        """Suite deve retornar todas as métricas"""
        result = self.evaluator.run_suite("test", "test")
        
        assert "levenshtein_dist" in result
        assert "levenshtein_sim" in result
        assert "cosine_sim" in result
        assert "is_identical" in result
    
    def test_identical_detection(self):
        """Deve detectar strings idênticas"""
        result = self.evaluator.run_suite("test", "test")
        assert result['is_identical'] == True
        assert result['levenshtein_sim'] == 100.0
```

#### 📝 Código: `tests/integration/test_pipeline.py`

```python
# tests/integration/test_pipeline.py
"""
Testes de integração para o pipeline completo.
"""

import pytest
import asyncio
from src.services.benchmark_service import BenchmarkService
from src.models.benchmark import BenchmarkResult

@pytest.mark.asyncio
async def test_benchmark_pipeline(sample_pdf, sample_gabarito, sample_models):
    """Testa pipeline completo de benchmark"""
    
    service = BenchmarkService()
    
    result = await service.run_benchmark(
        pdf_path=sample_pdf,
        gabarito=sample_gabarito,
        models=sample_models
    )
    
    # Verificações
    assert isinstance(result, BenchmarkResult)
    assert len(result.models) == len(sample_models)
    assert result.run_id is not None
    assert result.timestamp is not None

@pytest.mark.asyncio
async def test_invalid_pdf():
    """Deve falhar com PDF inválido"""
    
    service = BenchmarkService()
    
    with pytest.raises(Exception):
        await service.run_benchmark(
            pdf_path="/invalid/path.pdf",
            gabarito="Test gabarito",
            models=["groq/llama-3.3-70b-versatile"]
        )

@pytest.mark.asyncio
async def test_invalid_gabarito():
    """Deve falhar com gabarito muito curto"""
    
    service = BenchmarkService()
    
    with pytest.raises(Exception):
        await service.run_benchmark(
            pdf_path="tests/fixtures/sample_ata.pdf",
            gabarito="short",
            models=["groq/llama-3.3-70b-versatile"]
        )
```

---

## 🚀 PARTE 6: ESTRUTURA GITHUB PROFISSIONAL

### 6.1 README.md Completo

Veja arquivo separado: `README_TEMPLATE.md`

### 6.2 GitHub Actions Workflows

#### 📝 `.github/workflows/ci.yml`

```yaml
name: Continuous Integration

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        python-version: ['3.9', '3.10', '3.11']
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: ${{ matrix.python-version }}
    
    - name: Cache pip
      uses: actions/cache@v3
      with:
        path: ~/.cache/pip
        key: ${{ runner.os }}-pip-${{ hashFiles('**/requirements.txt') }}
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install -r requirements-dev.txt
    
    - name: Lint with Black
      run: black --check src/ tests/ ui/
    
    - name: Lint with Flake8
      run: flake8 src/ tests/ ui/
    
    - name: Type check with mypy
      run: mypy src/
    
    - name: Run pytest
      run: pytest tests/ --cov=src --cov-report=xml
    
    - name: Upload coverage to Codecov
      uses: codecov/codecov-action@v3
      with:
        files: ./coverage.xml
        flags: unittests
        name: codecov-umbrella

  security:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install security tools
      run: |
        pip install bandit safety
    
    - name: Run Bandit
      run: bandit -r src/ -f json -o bandit-report.json
    
    - name: Run Safety
      run: safety check --json
```

### 6.3 .gitignore Completo

```
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg

# Virtual Environments
venv/
ENV/
env/
.venv

# IDE
.vscode/
.idea/
*.swp
*.swo
*~
.DS_Store

# Testing
.tox/
.coverage
.coverage.*
.cache
nosetests.xml
coverage.xml
*.cover
.hypothesis/
.pytest_cache/
htmlcov/

# MLflow
mlruns/
mlflow.db

# Streamlit
.streamlit/
.streamlit_cache/

# Data & Logs
temp/
data/
output/
logs/
*.pdf
*.csv
*.xlsx

# Sensitive
.env
.env.local
secrets/
*.key
*.pem

# OS
Thumbs.db
.DS_Store
```

### 6.4 pyproject.toml Moderno

```toml
[build-system]
requires = ["setuptools>=65.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "benchmarking-llms"
version = "1.0.0"
description = "Sistema de Benchmarking para Extração de ATAs com LLMs"
readme = "README.md"
license = {text = "MIT"}
authors = [{name = "Seu Nome", email = "email@example.com"}]
requires-python = ">=3.9"
keywords = ["llm", "benchmark", "ata", "extraction", "streamlit"]

dependencies = [
    "streamlit>=1.28.0",
    "litellm>=1.0.0",
    "mlflow>=2.0.0",
    "python-dotenv>=1.0.0",
    "docling>=1.0.0",
    "jinja2>=3.1.0",
    "pylatexenc>=2.9",
    "pandas>=2.0.0",
    "plotly>=5.0.0",
    "scikit-learn>=1.3.0",
    "python-Levenshtein>=0.21.0",
    "openpyxl>=3.1.0",
    "python-json-logger>=2.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.4.0",
    "pytest-cov>=4.1.0",
    "pytest-asyncio>=0.21.0",
    "black>=23.0.0",
    "flake8>=6.0.0",
    "mypy>=1.0.0",
    "pre-commit>=3.0.0",
    "bandit>=1.7.0",
]

[project.urls]
Homepage = "https://github.com/username/benchmarking-llms"
Documentation = "https://github.com/username/benchmarking-llms/docs"
Repository = "https://github.com/username/benchmarking-llms"
Issues = "https://github.com/username/benchmarking-llms/issues"

[tool.black]
line-length = 100
target-version = ['py39', 'py310', 'py311']

[tool.isort]
profile = "black"
line_length = 100

[tool.mypy]
python_version = "3.9"
warn_return_any = true
warn_unused_configs = true
ignore_missing_imports = true

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--cov=src --cov-report=term-missing --cov-report=html"
asyncio_mode = "auto"
```

---

## ✅ PARTE 7: CHECKLIST DE IMPLEMENTAÇÃO

### 🔴 FASE 1: CRÍTICA (1-2 semanas)

- [ ] **Remover arquivos temporários**
  - [ ] Deletar `test_*.py`
  - [ ] Deletar ou completar `main.py`
  - [ ] Deletar `temp/` e `validation_logs/` se vazio

- [ ] **Criar estrutura base**
  - [ ] Criar pastas `ui/`, `src/services/`, `src/models/`
  - [ ] Criar `src/exceptions.py`
  - [ ] Criar `src/logger.py`
  - [ ] Criar `src/container.py`

- [ ] **Refatorar app.py**
  - [ ] Extrair sidebar para `ui/components/sidebar.py`
  - [ ] Criar `ui/pages/home.py` (dashboard)
  - [ ] Criar `ui/pages/benchmark.py` (execução)
  - [ ] Limpar `ui/app.py`

- [ ] **Implementar logging**
  - [ ] Setup em `src/logger.py`
  - [ ] Substituir `print()` com `logger.info()`
  - [ ] Adicionar logging em cada módulo

- [ ] **Criar GitHub structure**
  - [ ] README.md
  - [ ] LICENSE
  - [ ] .gitignore
  - [ ] CONTRIBUTING.md

---

### 🟠 FASE 2: IMPORTANTE (2-3 semanas)

- [ ] **Implementar tipagem**
  - [ ] Criar `src/models/benchmark.py`
  - [ ] Adicionar type hints em todos os módulos
  - [ ] Configurar mypy

- [ ] **Criar service layer**
  - [ ] `src/services/benchmark_service.py`
  - [ ] `src/services/export_service.py`
  - [ ] `src/services/comparison_service.py`

- [ ] **Implementar validação**
  - [ ] `src/utils/validators.py`
  - [ ] `src/utils/env_manager.py`
  - [ ] Validar todos os inputs

- [ ] **Testes automatizados**
  - [ ] Criar `tests/unit/`
  - [ ] Criar `tests/integration/`
  - [ ] Configurar pytest
  - [ ] Atingir 80% cobertura

- [ ] **GitHub Actions**
  - [ ] `.github/workflows/ci.yml`
  - [ ] `.github/workflows/tests.yml`
  - [ ] Setup codecov

---

### 🟡 FASE 3: OPCIONAIS (3+ semanas)

- [ ] **Persistência de dados**
  - [ ] Criar `src/database/db.py`
  - [ ] Implementar histórico
  - [ ] UI para histórico

- [ ] **Cache e performance**
  - [ ] `src/utils/cache.py`
  - [ ] Cache em PDF extraction
  - [ ] Cache em LLM calls

- [ ] **UI avançada**
  - [ ] Redesign completo
  - [ ] Dark mode refinado
  - [ ] Responsive design

- [ ] **API REST**
  - [ ] FastAPI server
  - [ ] Endpoints principais
  - [ ] Documentação Swagger

- [ ] **Docker**
  - [ ] Dockerfile
  - [ ] docker-compose.yml
  - [ ] Deploy em container

---

## 📊 ESTIMATIVA DE ESFORÇO

```
FASE 1 (Crítica):           40-60 horas
FASE 2 (Importante):        50-80 horas
FASE 3 (Opcionais):         40-100 horas

TOTAL RECOMENDADO:          90-240 horas (1-6 meses)

PRIORIDADE MÍNIMA:
- Remover test_*.py
- Refatorar app.py
- Implementar logging
- GitHub structure
= ~40 horas = 1 semana dedicada
```

---

## 🎯 PRÓXIMOS PASSOS

### Hoje (Dia 1)
1. Remover `test_*.py`
2. Criar estrutura `src/` correta
3. Criar `src/logger.py`
4. Começar refatoração de `app.py`

### Semana 1
5. Modularizar app.py completamente
6. Implementar logging em todos os módulos
7. Criar GitHub structure profissional

### Semana 2-3
8. Criar service layer
9. Implementar tipagem completa
10. Escrever testes automatizados

### Semana 4+
11. UI redesign
12. Persistência de dados
13. API REST
14. Deploy profissional

---

## 📚 REFERÊNCIAS

- [PEP 8 - Style Guide](https://pep8.org/)
- [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html)
- [FastAPI Best Practices](https://fastapi.tiangolo.com/)
- [Pytest Documentation](https://docs.pytest.org/)
- [Streamlit Best Practices](https://docs.streamlit.io/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)

---

## ✨ CONCLUSÃO

Com a implementação dessas melhorias, o projeto **LLM Benchmarking Pro** se tornará:

✅ **Profissional** - Pronto para GitHub/portfólio  
✅ **Maintível** - Código limpo e modularizado  
✅ **Testável** - Suite completa de testes  
✅ **Seguro** - Validação e logging apropriados  
✅ **Escalável** - Arquitetura preparada para crescimento  
✅ **Documentado** - README, docstrings, type hints  

**Saúde do Projeto: 6.5/10 → 9+/10** 🚀

---

**Documento gerado:** 27 de Maio de 2026  
**Status:** Pronto para implementação  
**Versão:** 1.0.0
