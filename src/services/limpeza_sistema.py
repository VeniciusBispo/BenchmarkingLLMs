# -*- coding: utf-8 -*-
"""Limpeza de texto extraído de atas (comum aos caminhos PDF nativo e OCR).

Portado de app/pdf/cleaner.py do projeto Processamento-Inteligente-de-Atas-com-LLMs.
"""

import math
import re
from collections import Counter

_LINHA_NUMERO_RE = re.compile(r"^\d{1,3}$")
_RE_FONTE_SYMBOL = re.compile("[\uf020-\uf0ff]")


def decodificar_fonte_symbol(texto: str) -> str:
    """Troca letras da fonte Symbol pelo caractere real (U+F0B0 -> °).

    PDFs digitados com essa fonte trazem códigos de uso privado (U+F020 a
    U+F0FF), cujo byte final é a posição na tabela da fonte. A tabela vem do
    pypdf (módulo interno): sem ela, os códigos ficam como estão.
    """
    if not _RE_FONTE_SYMBOL.search(texto):
        return texto
    try:
        from pypdf._codecs.symbol import _symbol_encoding as tabela
    except ImportError:
        return texto
    return _RE_FONTE_SYMBOL.sub(lambda m: tabela[ord(m.group()) - 0xF000] or "", texto)


def limpar_paginas(paginas: list[str]) -> str:
    """Remove ruído comum de atas institucionais (cabeçalho/rodapé repetido,
    numeração de linha isolada) e normaliza espaços, antes de enviar o texto
    para o prompt de estruturação via LLM.
    """
    paginas_sem_boilerplate = _remover_boilerplate_repetido(paginas)
    texto = decodificar_fonte_symbol("\n\n".join(paginas_sem_boilerplate))
    texto = _remover_numeros_linha_isolados(texto)
    texto = _normalizar_espacos(texto)
    return texto


def _remover_boilerplate_repetido(paginas: list[str], min_repeticoes: int = 2) -> list[str]:
    """Remove linhas que se repetem em várias páginas (cabeçalho/rodapé institucional).

    Atas de página única não sofrem alteração (não há repetição possível).
    """
    if len(paginas) < min_repeticoes:
        return paginas

    linhas_por_pagina = [
        [linha.strip() for linha in pagina.splitlines() if linha.strip()] for pagina in paginas
    ]
    contagem = Counter(linha for linhas in linhas_por_pagina for linha in set(linhas))
    # Cabeçalho/rodapé aparece em (quase) todas as páginas; uma linha real do
    # texto que se repete em só duas páginas não pode ser apagada.
    minimo = max(min_repeticoes, math.ceil(0.8 * len(paginas)))
    boilerplate = {
        linha for linha, ocorrencias in contagem.items() if ocorrencias >= minimo and len(linha) > 3
    }

    # A 1ª página fica intacta: o título da ata ("ATA DA SEGUNDA REUNIÃO
    # ORDINÁRIA REALIZADA EM ...") se repete como cabeçalho em todas as
    # páginas, e é a única fonte da ordem da reunião para a LLM.
    return ["\n".join(linhas_por_pagina[0])] + [
        "\n".join(linha for linha in linhas if linha not in boilerplate)
        for linhas in linhas_por_pagina[1:]
    ]


def _remover_numeros_linha_isolados(texto: str) -> str:
    """Remove linhas compostas só por números (numeração de linha da ata original)."""
    linhas = texto.splitlines()
    return "\n".join(linha for linha in linhas if not _LINHA_NUMERO_RE.match(linha.strip()))


def _normalizar_espacos(texto: str) -> str:
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()
