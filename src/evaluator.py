import re
import Levenshtein
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from typing import Dict, Any

from src.logger import logger
from src.services.markdown_table import conteudo_tabela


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
            extra={"distance": dist, "similarity": similarity}
        )
        
        return {
            "distancia": dist,
            "similaridade_percentual": similarity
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
        except Exception as e:
            self.log.error("Error calculating cosine similarity", exc_info=True)
            return 0.0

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

        return {
            "levenshtein_dist": lev["distancia"],
            "levenshtein_sim": lev["similaridade_percentual"],
            "levenshtein_sim_bruto": lev_bruto["similaridade_percentual"],
            "cosine_sim": cos,
            "is_identical": self.validar_equivalencia(conteudo_gerado, conteudo_gabarito)
        }

evaluator = LLMEvaluator()
