# Contributing to LLM Benchmarking Pro

Obrigado por considerar contribuir! Aqui estão algumas diretrizes.

## Como Contribuir

1. **Fork** o repositório
2. **Clone** seu fork
3. **Crie uma branch** para sua feature: `git checkout -b feature/MinhaFeature`
4. **Faça seu trabalho** seguindo os padrões abaixo
5. **Commit** com mensagens descritivas: `git commit -m 'Add: Descrição clara'`
6. **Push** para sua branch: `git push origin feature/MinhaFeature`
7. **Abra um Pull Request**

## Padrões de Código

### Formatação

```bash
# Use black para formatação
black src/ ui/ tests/

# Limpe imports com isort
isort src/ ui/ tests/

# Verifique tipos
mypy src/
```

### Type Hints

Todas as funções devem ter type hints:

```python
from typing import Optional, List, Dict

def processar_benchmark(
    pdf_path: str,
    modelos: List[str],
    timeout: Optional[int] = None
) -> Dict[str, float]:
    """Processa benchmark e retorna resultados."""
    ...
```

### Docstrings

Use docstrings em Google format:

```python
def calcula_similaridade(texto1: str, texto2: str) -> float:
    """
    Calcula similaridade entre dois textos.
    
    Args:
        texto1: Primeiro texto para comparação
        texto2: Segundo texto para comparação
    
    Returns:
        Score de similaridade entre 0 e 1
    
    Raises:
        ValueError: Se textos vazios
    """
    ...
```

### Logging

Use o logger estruturado:

```python
from src.logger import logger

def minha_funcao():
    log = logger.getChild("minha_funcao")
    log.info("Iniciando processamento", extra={"user_id": 123})
    try:
        # código
        pass
    except Exception as e:
        log.error("Erro ao processar", extra={"error": str(e)}, exc_info=True)
        raise
```

### Testes

Escreva testes para novas features:

```python
# tests/unit/test_novo_modulo.py
import pytest
from src.novo_modulo import minha_funcao

def test_minha_funcao_valido():
    """Testa caso válido"""
    resultado = minha_funcao("input")
    assert resultado == "esperado"

def test_minha_funcao_invalido():
    """Testa caso inválido"""
    with pytest.raises(ValueError):
        minha_funcao("")
```

## Commits

Formato recomendado:

```
Type(scope): Descrição breve

Descrição mais detalhada se necessário.

Fixes #123
```

### Types

- `feat`: Nova feature
- `fix`: Correção de bug
- `docs`: Documentação
- `style`: Formatação (sem mudança de lógica)
- `refactor`: Refatoração de código
- `perf`: Otimização de performance
- `test`: Adição ou modificação de testes
- `chore`: Tarefas de manutenção

## Code Review

Seu PR será revisado por maintainers. Esperamos:

- ✅ Testes passando
- ✅ Cobertura de teste adequada
- ✅ Sem erros de type checking
- ✅ Formatação com black
- ✅ Documentação atualizada
- ✅ Commits descritivos

## Reportar Bugs

Use GitHub Issues para reportar bugs. Inclua:

- Descrição clara do problema
- Passos para reproduzir
- Comportamento esperado
- Comportamento atual
- Screenshots se aplicável
- Ambiente (Python version, OS, etc)

## Sugestões de Melhorias

Abra uma Discussion ou Issue com a label `enhancement`.

---

Obrigado por contribuir! 🚀
