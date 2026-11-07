"""Leitura das tabelas Markdown devolvidas pelas LLMs e dos gabaritos."""

import re
from typing import List, Optional, Tuple

_SEPARADOR = re.compile(r"^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$")
_BARRA = re.compile(r"(?<!\\)\|")
# Fim de linha com "\": a célula continua na linha seguinte.
_CONTINUA = re.compile(r"\s*\\\s*\|?$")
# Quebra de linha escrita como texto dentro da célula: "\n" literal ou <br>.
_QUEBRA_NA_CELULA = re.compile(r"\s*(?:\\n|<br\s*/?>)\s*", re.IGNORECASE)
_ESPACOS = re.compile(r"\s+")


def _celulas(linha: str) -> List[str]:
    partes = _BARRA.split(linha)
    if partes and not partes[0].strip():
        partes = partes[1:]
    if partes and not partes[-1].strip():
        partes = partes[:-1]
    return [
        _QUEBRA_NA_CELULA.sub(" ", parte.replace("\\|", "|")).strip() for parte in partes
    ]


def ler_tabela(markdown: str) -> Tuple[Optional[List[str]], List[List[str]]]:
    """Retorna (cabeçalho, linhas), juntando células quebradas em várias linhas.

    O cabeçalho é a linha seguida do separador ou, sem separador, a primeira
    linha cuja primeira célula começa com "Data". Sem isso, é None. Texto fora
    da tabela (cercas de código, comentários da LLM) é ignorado.
    """
    if not markdown or not isinstance(markdown, str):
        return None, []

    linhas: List[List[str]] = []
    cabecalho_separado = False
    aberta = False
    for bruta in markdown.splitlines():
        linha = bruta.strip()
        if not linha:
            continue
        if linha.startswith("|") and _SEPARADOR.match(linha):
            cabecalho_separado = cabecalho_separado or len(linhas) == 1
            aberta = False
            continue
        if not linha.startswith("|") and not aberta:
            continue

        continua = bool(_CONTINUA.search(linha))
        texto = _CONTINUA.sub("", linha) if continua else linha
        celulas = _celulas(texto)
        if linha.startswith("|"):
            linhas.append(celulas)
        elif celulas:
            linhas[-1][-1] = f"{linhas[-1][-1]} {celulas[0]}".strip()
            linhas[-1].extend(celulas[1:])
        aberta = continua or not linha.endswith("|")

    if not linhas:
        return None, []
    primeira = linhas[0][0].lower() if linhas[0] else ""
    if cabecalho_separado or primeira.startswith("data"):
        return linhas[0], linhas[1:]
    return None, linhas


def conteudo_tabela(markdown: str) -> str:
    """Texto das células, uma linha por registro, sem a formatação da tabela.

    Sem tabela reconhecível, devolve o texto com os espaços normalizados, para
    que uma resposta fora do formato ainda possa ser comparada.
    """
    _, linhas = ler_tabela(markdown)
    if not linhas:
        return _ESPACOS.sub(" ", markdown or "").strip()
    return "\n".join(
        " | ".join(_ESPACOS.sub(" ", celula).strip() for celula in linha)
        for linha in linhas
    )
