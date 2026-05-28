# 🚀 Guia de Próximos Passos - FASE 2

**Status Atual:** ✅ FASE 1 Completa  
**Próximo:** 🟠 FASE 2 - Implementação de Service Layer e Persistência  
**Estimativa:** 2-3 semanas | 50-80 horas

---

## 📋 FASE 2: O Que Implementar

### 1️⃣ Service Layer (Arquitetura)

#### 📝 Criar `src/services/benchmark_service.py`

```python
# Pseudocódigo da estrutura
class BenchmarkService:
    async def run_benchmark(
        self,
        pdf_path: str,
        gabarito: str,
        models: List[str],
        max_concurrent: int = 3
    ) -> BenchmarkResult:
        """Executa benchmark completo"""
        
        # 1. Validar inputs
        # 2. Extrair texto do PDF
        # 3. Processar modelos em paralelo
        # 4. Calcular métricas
        # 5. Validar LaTeX
        # 6. Salvar no banco
        # 7. Retornar resultado
```

**Trabalho:**
- [ ] Implementar orquestração do pipeline
- [ ] Adicionar tratamento de erros
- [ ] Adicionar logging contextualizado
- [ ] Criar 80% de cobertura de testes
- [ ] Exemplo: `MELHORIAS_RECOMENDADAS.md` linhas 150-300

**Tempo Estimado:** 8-10 horas

---

### 2️⃣ Pages do Streamlit (UI)

#### 📝 Criar `ui/pages/home.py`

Dashboard principal com métricas.

#### 📝 Criar `ui/pages/benchmark.py`

Página para executar benchmark.

#### 📝 Criar `ui/pages/results.py`

Exibir resultados com gráficos.

#### 📝 Criar `ui/pages/history.py`

Histórico de benchmarks anteriores.

**Trabalho:**
- [ ] Estruturar cada página
- [ ] Integrar com sidebar
- [ ] Adicionar componentes de visualização
- [ ] Exemplo: `MELHORIAS_RECOMENDADAS.md` linhas 400-600

**Tempo Estimado:** 10-15 horas

---

### 3️⃣ Banco de Dados (Persistência)

#### 📝 Criar `src/database/db.py`

```python
class BenchmarkDatabase:
    def save_benchmark(self, result: BenchmarkResult) -> str:
        """Salva resultado no banco"""
        # SQLite schema
        
    def get_benchmark(self, run_id: str) -> BenchmarkResult:
        """Recupera resultado anterior"""
        
    def list_benchmarks(self, limit: int = 100) -> List[BenchmarkResult]:
        """Lista todos os benchmarks"""
```

**Trabalho:**
- [ ] Criar schema SQLite
- [ ] Implementar CRUD operations
- [ ] Adicionar migrations
- [ ] Criar testes de integração
- [ ] Exemplo: `MELHORIAS_RECOMENDADAS.md` linhas 1100+

**Tempo Estimado:** 8-10 horas

---

### 4️⃣ Testes Expandidos

#### 📝 Expandir cobertura para 80%+

**Trabalho:**
- [ ] `tests/unit/test_benchmark_service.py` (20+ testes)
- [ ] `tests/unit/test_database.py` (15+ testes)
- [ ] `tests/integration/test_pipeline.py` (10+ testes)
- [ ] `tests/integration/test_export.py` (10+ testes)

**Tempo Estimado:** 10-15 horas

---

### 5️⃣ GitHub Actions CI/CD

#### Melhorar `.github/workflows/ci.yml`

**Trabalho:**
- [ ] Estender pipeline com mais checks
- [ ] Adicionar security scanning
- [ ] Configurar codecov
- [ ] Adicionar artifact uploads

**Tempo Estimado:** 3-5 horas

---

## 🎯 Prioridades de FASE 2

### 🔴 CRÍTICA (Faça primeiro)
1. **Service Layer** - Orquestra todo o pipeline
2. **Persistência (SQLite)** - Salva histórico

### 🟠 IMPORTANTE (Depois)
3. **Pages do Streamlit** - Interface para usuários
4. **Testes Expandidos** - Qualidade de código

### 🟡 OPCIONAL (Se tiver tempo)
5. **GitHub Actions** - CI/CD aprimorado

---

## 📝 Estrutura de Trabalho Recomendada

### Semana 1: Service Layer + Database
```
Segunda-Terça:   Implementar BenchmarkService
Quarta-Quinta:   Implementar BenchmarkDatabase
Sexta:           Testes de integração
```

### Semana 2: Pages + Testes
```
Segunda-Terça:   Pages do Streamlit
Quarta-Quinta:   Expandir suite de testes
Sexta:           Revisão e ajustes
```

### Semana 3: Polimento + CI/CD
```
Segunda-Terça:   Melhorar GitHub Actions
Quarta-Quinta:   Testes finais
Sexta:           Documentação + release v1.1
```

---

## 🧪 Template de Teste para FASE 2

```python
# tests/unit/test_benchmark_service.py
import pytest
from src.services.benchmark_service import BenchmarkService
from src.models.benchmark import BenchmarkResult

@pytest.fixture
def service():
    return BenchmarkService()

@pytest.fixture
def sample_benchmark():
    return {
        "pdf_path": "tests/fixtures/sample.pdf",
        "gabarito": "Data: 15/05/2026. Participantes: João.",
        "models": ["groq/llama-3.3-70b-versatile"]
    }

class TestBenchmarkService:
    @pytest.mark.asyncio
    async def test_run_benchmark(self, service, sample_benchmark):
        """Testa execução completa do benchmark"""
        result = await service.run_benchmark(**sample_benchmark)
        assert isinstance(result, BenchmarkResult)
        assert len(result.models) > 0
    
    @pytest.mark.asyncio
    async def test_invalid_pdf(self, service):
        """Testa erro com PDF inválido"""
        with pytest.raises(ValidationError):
            await service.run_benchmark(
                pdf_path="/invalid.pdf",
                gabarito="test",
                models=["groq/llama-3.3-70b-versatile"]
            )
    
    # ... mais 20+ testes
```

---

## 🔗 Referências Úteis

- `MELHORIAS_RECOMENDADAS.md` - Especificação técnica completa
- `MIGRATION_GUIDE.md` - Guia de estrutura atual
- `README.md` - Documentação geral
- `tests/conftest.py` - Fixtures disponíveis

---

## ✅ Checklist de FASE 2

### Service Layer
- [ ] Criar BenchmarkService com async
- [ ] Implementar orquestração de modelos
- [ ] Adicionar parallelização
- [ ] Adicionar tratamento de erros
- [ ] Adicionar logging completo
- [ ] 80%+ cobertura de testes

### Banco de Dados
- [ ] Design de schema SQLite
- [ ] Implementar CRUD operations
- [ ] Adicionar migrations
- [ ] Testar transações
- [ ] 80%+ cobertura de testes

### Pages Streamlit
- [ ] Página home (dashboard)
- [ ] Página benchmark (execução)
- [ ] Página results (visualização)
- [ ] Página history (histórico)
- [ ] Integração com sidebar

### Testes Expandidos
- [ ] 50+ novos testes
- [ ] 80%+ cobertura total
- [ ] Testes de integração
- [ ] Testes de performance
- [ ] Testes de segurança

---

## 🚀 Comando para Começar

```bash
# 1. Crie novo branch para FASE 2
git checkout -b feature/phase2-service-layer

# 2. Crie arquivo inicial
touch src/services/benchmark_service.py

# 3. Crie testes
touch tests/unit/test_benchmark_service.py

# 4. Implemente seguindo o padrão
# - Use logging
# - Use type hints
# - Use docstrings
# - Escreva testes

# 5. Verifique qualidade
python -m pytest tests/ -v --cov=src

# 6. Commit
git add .
git commit -m "feat: Implementar BenchmarkService"

# 7. Push
git push origin feature/phase2-service-layer
```

---

## 📊 Métricas de Sucesso FASE 2

| Métrica | Alvo |
|---------|------|
| **Cobertura de Testes** | 80%+ |
| **Testes Passando** | 100% |
| **Type Hints** | 100% |
| **Docstrings** | 100% |
| **Lint Errors** | 0 |
| **Score Geral** | 9/10+ |

---

## 💡 Dicas Importantes

### 1. Comece pelo Service Layer
Sem o service layer, é difícil integrar tudo depois.

### 2. Escreva testes ENQUANTO implementa
Não deixa para depois.

### 3. Use logging em todos os pontos críticos
Facilita debug e monitoring.

### 4. Mantenha commits frequentes
Commits pequenos e bem descritos.

### 5. Não sobre-engenharia
Faça funcionar primeiro, otimize depois.

---

## 🎯 Conclusion

A **FASE 1 foi concluída com sucesso!** 🎉

Agora é hora de implementar a **FASE 2** para atingir o próximo nível de maturidade do projeto.

**Seguindo este guia, você conseguirá:**
- ✅ Manter code quality
- ✅ Adicionar funcionalidades importantes
- ✅ Expandir suite de testes
- ✅ Atingir 9+/10 na saúde do projeto

---

**Bom trabalho! 🚀**

Próximo checkpoint: **FASE 2 - v1.1** em ~3 semanas
