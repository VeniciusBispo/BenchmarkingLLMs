"""
Data models para benchmark com type hints completos.
"""

from typing import TypedDict, List, Dict, Optional
from dataclasses import dataclass, asdict
from datetime import datetime


class MetricsDict(TypedDict):
    """Métricas de similaridade"""

    levenshtein_dist: int
    levenshtein_sim: float  # 0-100
    cosine_sim: float  # 0-1
    is_identical: bool


@dataclass
class ModelResult:
    """Resultado de um modelo individual"""

    model: str
    provider: str
    content: str
    metrics: MetricsDict
    cost: float  # USD
    latency: float  # segundos
    latex_valid: bool
    latex_errors: str = ""
    status: str = "success"

    @property
    def similarity_score(self) -> float:
        """Score ponderado: 60% Levenshtein + 40% Cosseno"""
        lev_weight = self.metrics["levenshtein_sim"] * 0.6
        cos_weight = self.metrics["cosine_sim"] * 100 * 0.4
        return lev_weight + cos_weight

    def to_dict(self) -> Dict:
        """Converte para dicionário"""
        return asdict(self)

    @classmethod
    def from_error(cls, model: str, error: str) -> "ModelResult":
        """Factory para resultado com erro"""
        return cls(
            model=model,
            provider=model.split("/")[0].upper(),
            content="",
            metrics={
                "levenshtein_dist": 0,
                "levenshtein_sim": 0.0,
                "cosine_sim": 0.0,
                "is_identical": False,
            },
            cost=0.0,
            latency=0.0,
            latex_valid=False,
            latex_errors=error,
            status="error",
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
        return (
            max(successful, key=lambda x: x.similarity_score) if successful else None
        )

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

    def to_dict(self) -> Dict:
        """Converte para dicionário"""
        return {
            "run_id": self.run_id,
            "pdf_name": self.pdf_name,
            "timestamp": self.timestamp.isoformat(),
            "template": self.template,
            "models": [m.to_dict() for m in self.models],
        }
