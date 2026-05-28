"""
Testes para data models.
"""

import pytest
from datetime import datetime

from src.models.benchmark import BenchmarkResult, ModelResult


class TestModelResult:
    """Testes para ModelResult"""

    @pytest.fixture
    def sample_model(self):
        """Cria modelo de exemplo"""
        return ModelResult(
            model="groq/llama-3.3-70b-versatile",
            provider="GROQ",
            content="Test content",
            metrics={
                "levenshtein_dist": 5,
                "levenshtein_sim": 85.0,
                "cosine_sim": 0.92,
                "is_identical": False,
            },
            cost=0.001,
            latency=1.5,
            latex_valid=True,
        )

    def test_similarity_score(self, sample_model):
        """Testa cálculo do score de similaridade"""
        # 60% de 85.0 + 40% de (0.92 * 100)
        # = 51.0 + 36.8 = 87.8
        expected = 85.0 * 0.6 + 0.92 * 100 * 0.4
        assert sample_model.similarity_score == pytest.approx(expected, 0.1)

    def test_from_error(self):
        """Testa factory para modelo com erro"""
        model = ModelResult.from_error("test/model", "API error")
        assert model.status == "error"
        assert model.content == ""
        assert model.similarity_score == 0.0

    def test_to_dict(self, sample_model):
        """Testa conversão para dicionário"""
        data = sample_model.to_dict()
        assert data["model"] == "groq/llama-3.3-70b-versatile"
        assert data["status"] == "success"


class TestBenchmarkResult:
    """Testes para BenchmarkResult"""

    @pytest.fixture
    def sample_benchmark(self):
        """Cria benchmark de exemplo"""
        model1 = ModelResult(
            model="groq/llama-3.3-70b-versatile",
            provider="GROQ",
            content="Test content 1",
            metrics={
                "levenshtein_dist": 5,
                "levenshtein_sim": 90.0,
                "cosine_sim": 0.95,
                "is_identical": False,
            },
            cost=0.001,
            latency=1.0,
            latex_valid=True,
        )

        model2 = ModelResult(
            model="gemini/gemini-2.5-flash",
            provider="GEMINI",
            content="Test content 2",
            metrics={
                "levenshtein_dist": 10,
                "levenshtein_sim": 80.0,
                "cosine_sim": 0.85,
                "is_identical": False,
            },
            cost=0.0015,
            latency=2.0,
            latex_valid=True,
        )

        return BenchmarkResult(
            run_id="test_run_001",
            pdf_name="test_ata.pdf",
            models=[model1, model2],
            timestamp=datetime.now(),
        )

    def test_best_model(self, sample_benchmark):
        """Testa seleção do melhor modelo"""
        best = sample_benchmark.best_model
        assert best is not None
        assert best.model == "groq/llama-3.3-70b-versatile"

    def test_cheapest_model(self, sample_benchmark):
        """Testa seleção do modelo mais barato"""
        cheapest = sample_benchmark.cheapest_model
        assert cheapest is not None
        assert cheapest.cost == 0.001

    def test_fastest_model(self, sample_benchmark):
        """Testa seleção do modelo mais rápido"""
        fastest = sample_benchmark.fastest_model
        assert fastest is not None
        assert fastest.latency == 1.0
