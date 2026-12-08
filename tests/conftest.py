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
def sample_gabarito():
    """Retorna gabarito de exemplo"""
    return (
        "Data: 15/05/2026. "
        "Participantes: João, Maria, Pedro. "
        "Decisão: Aprovado por unanimidade. "
        "Próxima reunião: 22/05/2026."
    )


@pytest.fixture
def sample_models():
    """Retorna lista de modelos"""
    return [
        "groq/openai/gpt-oss-120b",
        "gemini/gemini-3.5-flash-lite",
    ]
