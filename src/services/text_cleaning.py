"""Limpeza determinística do texto da ata antes de enviá-lo à LLM."""

import re

_ISOLADO = re.compile(r"^\s*(\d{1,3})\s*$")
_NO_INICIO = re.compile(r"^\s*(\d{1,3})(?:\s*[|—–-])?\s+(?=\S)")
_DISTANCIA_MAX_LINHAS = 6
_SALTO_MAX = 3


def _em_sequencia(a: int, b: int) -> bool:
    # Módulo 100: o OCR pode ler "18" como "118".
    return 0 < min((a - b) % 100, (b - a) % 100) <= _SALTO_MAX


def remover_numeracao_linhas(texto: str) -> str:
    """Remove a numeração da margem das atas, isolada ou colada ao início da linha.

    Número no início da linha só é retirado quando há outro próximo em
    sequência, para preservar texto real como "10 de abril".
    """
    linhas = texto.split("\n")
    candidatos = []
    for indice, linha in enumerate(linhas):
        achado = _ISOLADO.match(linha) or _NO_INICIO.match(linha)
        if achado:
            candidatos.append((indice, int(achado.group(1))))

    saida = list(linhas)
    remover = set()
    for posicao, (indice, numero) in enumerate(candidatos):
        vizinhos = candidatos[max(0, posicao - 2) : posicao] + candidatos[posicao + 1 : posicao + 3]
        tem_sequencia = any(
            abs(indice - outro_indice) <= _DISTANCIA_MAX_LINHAS and _em_sequencia(numero, outro)
            for outro_indice, outro in vizinhos
        )
        if _ISOLADO.match(linhas[indice]):
            remover.add(indice)
        elif tem_sequencia:
            saida[indice] = _NO_INICIO.sub("", linhas[indice], count=1)

    return "\n".join(linha for indice, linha in enumerate(saida) if indice not in remover)
