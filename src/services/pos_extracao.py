# -*- coding: utf-8 -*-
"""Ajustes nos pontos de pauta devolvidos pela IA, antes de salvar.

O histórico é remontado a partir dos campos ('Item {numero}. {titulo}.
{descricao_completa}' e, no fim, a fórmula de encerramento gerada a partir de
lavrada_por). Por isso a descrição não pode trazer o prefixo 'Item N.' nem a
fórmula de encerramento: os dois sairiam repetidos no documento. O prompt já
pede isso; aqui fica a garantia, porque a IA nem sempre obedece.

Também corrige duas confusões do OCR observadas nas atas do DSI:
- '—' no lugar de '–' (as atas usam o travessão curto; nenhum ponto
  cadastrado tem '—');
- '$' no lugar de '§' antes de número ('§ 3º'), exceto em 'R$'.

Este arquivo é copiado sem alteração para o repositório do benchmark
(src/services/pos_extracao.py), que mede a extração do sistema.
"""

import re
from typing import Any, Dict

_PREFIXO_ITEM = re.compile(r"^\s*item\s+(\d+)\s*\.\s*", re.IGNORECASE)
_ENCERRAMENTO = re.compile(r"\s*N[ãa]o havendo mais nada a tratar\b.*$", re.IGNORECASE | re.DOTALL)
_PARAGRAFO = re.compile(r"(?<![Rr])\$(?=\s*\d)")


def _corrigir_caracteres(texto: str) -> str:
    return _PARAGRAFO.sub("§", texto.replace("—", "–"))


def limpar_descricao(descricao: str, numero: Any = None) -> str:
    texto = descricao or ""
    prefixo = _PREFIXO_ITEM.match(texto)
    # Só remove se for o número deste ponto: 'Item 3 da resolução...' fica.
    if prefixo and (numero is None or prefixo.group(1) == str(numero).strip()):
        texto = texto[prefixo.end() :]
    texto = _ENCERRAMENTO.sub("", texto)
    return _corrigir_caracteres(texto).strip()


def limpar_pontos(dados: Dict[str, Any]) -> Dict[str, Any]:
    """Aplica os ajustes em todos os pontos de `dados['pontos']`, no lugar."""
    pontos = dados.get("pontos")
    if not isinstance(pontos, list):
        return dados
    for ponto in pontos:
        if not isinstance(ponto, dict):
            continue
        if isinstance(ponto.get("titulo"), str):
            ponto["titulo"] = _corrigir_caracteres(ponto["titulo"]).strip()
        if isinstance(ponto.get("descricao_completa"), str):
            ponto["descricao_completa"] = limpar_descricao(
                ponto["descricao_completa"], ponto.get("numero")
            )
    return dados
