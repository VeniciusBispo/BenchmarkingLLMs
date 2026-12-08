from collections import Counter
import re
import unicodedata
from typing import Any, Dict, List, Optional

import Levenshtein
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.logger import logger
from src.services.markdown_table import conteudo_tabela, ler_tabela

_NAO_ALFANUM = re.compile(r"[^a-z0-9]+")

# Pesos do Score Geral (0–100%):
# - 35% Campos Exatos: acurácia estruturada nas colunas de metadados da tabela
# - 30% Token F1: sobreposição lexical por palavras (robusto a paráfrases e reordenação)
# - 25% Cosseno TF-IDF (x100): similaridade semântica/termo-ponderada
# - 10% Levenshtein: fidelidade textual caractere a caractere
SCORE_WEIGHTS = {
    "campos_exatos": 0.35,
    "token_f1": 0.30,
    "cosine": 0.25,
    "levenshtein": 0.10,
}


def normalizar_texto(texto: str) -> str:
    """Normaliza texto para comparação tolerante a acentos, caixa e pontuação."""
    if not texto:
        return ""
    sem_acentos = "".join(
        ch for ch in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(ch)
    )
    return _NAO_ALFANUM.sub(" ", sem_acentos.lower()).strip()


def _tokenizar(texto: str) -> List[str]:
    normalizado = normalizar_texto(texto)
    return normalizado.split() if normalizado else []


class LLMEvaluator:
    def __init__(self):
        self.vectorizer = TfidfVectorizer()
        self.log = logger.getChild("LLMEvaluator")
        self.log.info("LLMEvaluator initialized")

    def calcula_levenshtein(self, gerado: str, gabarito: str) -> Dict[str, Any]:
        dist = Levenshtein.distance(gerado, gabarito)
        max_len = max(len(gerado), len(gabarito))
        similarity = ((max_len - dist) / max_len * 100) if max_len > 0 else 100.0

        self.log.debug(
            "Levenshtein calculated",
            extra={"distance": dist, "similarity": similarity},
        )

        return {
            "distancia": dist,
            "similaridade_percentual": similarity,
        }

    def calcula_cosseno(self, gerado: str, gabarito: str) -> float:
        if not gerado or not gabarito:
            self.log.debug("Empty strings for cosine similarity")
            return 0.0
        try:
            tfidf = self.vectorizer.fit_transform([gerado, gabarito])
            result = float(cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0])
            self.log.debug("Cosine similarity calculated", extra={"score": result})
            return result
        except Exception:
            self.log.error("Error calculating cosine similarity", exc_info=True)
            return 0.0

    def calcula_token_f1(self, gerado: str, gabarito: str) -> float:
        """Calcula F1 em nível de tokens normalizados (0–100%), robusto a paráfrases."""
        tokens_gerado = _tokenizar(gerado)
        tokens_gabarito = _tokenizar(gabarito)
        if not tokens_gerado and not tokens_gabarito:
            return 100.0
        if not tokens_gerado or not tokens_gabarito:
            return 0.0

        comuns = sum((Counter(tokens_gerado) & Counter(tokens_gabarito)).values())
        if comuns == 0:
            return 0.0

        precision = comuns / len(tokens_gerado)
        recall = comuns / len(tokens_gabarito)
        return (2.0 * precision * recall / (precision + recall)) * 100.0

    def calcula_campos_exatos(self, gerado: str, gabarito: str) -> Optional[float]:
        """Compara linha a linha as colunas estruturadas de tabelas Markdown (0–100%).

        Avalia todas as colunas exceto a última (descrição em texto livre), com
        normalização de caixa, acentos, pontuação e espaços. Retorna:
        - ``None`` quando nenhuma das entradas é tabela Markdown (fallback texto livre);
        - ``0.0`` quando apenas uma das entradas é tabela Markdown.
        """
        _, linhas_gerado = ler_tabela(gerado)
        _, linhas_gabarito = ler_tabela(gabarito)
        if not linhas_gerado and not linhas_gabarito:
            return None
        if not linhas_gerado or not linhas_gabarito:
            return 0.0

        acertos = 0
        total = 0
        total_linhas = max(len(linhas_gerado), len(linhas_gabarito))
        for i in range(total_linhas):
            row_ger = linhas_gerado[i] if i < len(linhas_gerado) else None
            row_gab = linhas_gabarito[i] if i < len(linhas_gabarito) else None
            ref_row = row_gab if row_gab is not None else (row_ger or [])
            num_cols = len(ref_row)
            num_struct = max(1, num_cols - 1)
            total += num_struct
            if row_ger is None or row_gab is None:
                continue
            for c in range(num_struct):
                val_ger = normalizar_texto(row_ger[c]) if c < len(row_ger) else ""
                val_gab = normalizar_texto(row_gab[c]) if c < len(row_gab) else ""
                if val_ger == val_gab:
                    acertos += 1

        return (acertos / total * 100.0) if total > 0 else 100.0

    def calcula_score_geral(
        self,
        campos_exatos_sim: Optional[float],
        token_f1: float,
        cosine_sim: float,
        levenshtein_sim: float,
    ) -> float:
        """Calcula o score composto (0–100%) combinando métricas estruturadas e lexicais.

        Quando ``campos_exatos_sim`` não se aplica (entradas fora do formato de tabela),
        os pesos das demais métricas são renormalizados proporcionalmente.
        """
        componentes = [
            (SCORE_WEIGHTS["token_f1"], token_f1),
            (SCORE_WEIGHTS["cosine"], cosine_sim * 100.0),
            (SCORE_WEIGHTS["levenshtein"], levenshtein_sim),
        ]
        if campos_exatos_sim is not None:
            componentes.insert(0, (SCORE_WEIGHTS["campos_exatos"], campos_exatos_sim))

        peso_total = sum(peso for peso, _ in componentes)
        if peso_total <= 0:
            return 0.0
        return sum(peso * valor for peso, valor in componentes) / peso_total

    def validar_equivalencia(self, gerado: str, gabarito: str) -> bool:
        return Levenshtein.distance(gerado, gabarito) == 0

    def run_suite(self, gerado: str, gabarito: str) -> Dict[str, Any]:
        # Compara o conteúdo das células: largura de colunas, cercas de código e
        # nomes das colunas não dizem nada sobre a fidelidade da extração.
        conteudo_gerado = conteudo_tabela(gerado)
        conteudo_gabarito = conteudo_tabela(gabarito)
        lev = self.calcula_levenshtein(conteudo_gerado, conteudo_gabarito)
        lev_bruto = self.calcula_levenshtein(gerado, gabarito)
        cos = self.calcula_cosseno(conteudo_gerado, conteudo_gabarito)
        token_f1 = self.calcula_token_f1(conteudo_gerado, conteudo_gabarito)
        campos_exatos = self.calcula_campos_exatos(gerado, gabarito)
        score_geral = self.calcula_score_geral(
            campos_exatos_sim=campos_exatos,
            token_f1=token_f1,
            cosine_sim=cos,
            levenshtein_sim=lev["similaridade_percentual"],
        )

        return {
            "levenshtein_dist": lev["distancia"],
            "levenshtein_sim": lev["similaridade_percentual"],
            "levenshtein_sim_bruto": lev_bruto["similaridade_percentual"],
            "cosine_sim": cos,
            "campos_exatos_sim": campos_exatos,
            "token_f1": token_f1,
            "score_geral": score_geral,
            "is_identical": self.validar_equivalencia(conteudo_gerado, conteudo_gabarito),
        }


evaluator = LLMEvaluator()
