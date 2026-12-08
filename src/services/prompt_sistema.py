# -*- coding: utf-8 -*-
"""Prompt de extração do sistema de atas (TCC-Bruna, backend/extrator.py).

O benchmark precisa medir a mesma tarefa que o sistema executa em produção,
então o texto do prompt, a forma de envio (uma única mensagem, temperatura 0,
saída em JSON) e a leitura da resposta reproduzem `_parsear_com_gemini`.
Qualquer mudança no prompt do sistema deve ser copiada para cá;
tests/unit/test_prompt_sistema.py compara os dois quando o repositório do
sistema está ao lado deste.

A resposta em JSON é convertida para a tabela Markdown usada pelos
gabaritos, para que a métrica continue comparando ponto de pauta a ponto de
pauta.
"""

import json
import re
from typing import Any, Dict, List

from src.services.classificador_sistema import detectar_tipo, detectar_tipo_da_ata

PROMPT_SISTEMA = """Analise o texto de uma ata de reunião acadêmica e retorne um JSON com:
{
  "data_reuniao": "YYYY-MM-DD",
  "tipo_reuniao": um destes nomes, exatamente como escrito: {TIPOS_REUNIAO},
  "ordinaria_extraordinaria": "Ordinária" ou "Extraordinária",
  "ordem_reuniao": "Primeira" ou "Segunda" etc,
  "presidente_sessao": "nome completo",
  "lavrada_por": "nome completo de quem lavrou/redigiu a ata (secretário/membro) ou string vazia",
  "presentes": "nomes separados por vírgula",
  "ausentes": "nomes separados por vírgula ou string vazia",
  "pontos": [
    {
      "numero": "1",
      "titulo": "Ponto de pauta exatamente como descrito na pauta da ata",
      "descricao_completa": "Texto completo do ponto como consta na ata, sem o prefixo Item N."
    }
  ]
}
Regras: tipo_reuniao é o órgão que aparece no cabeçalho/título da ata; se nenhum nome
corresponder, use string vazia. data_reuniao no formato YYYY-MM-DD. A descricao_completa começa
logo depois de "Item N." e termina antes do próximo item. Não inclua na descricao_completa a
fórmula de encerramento da reunião ("Não havendo mais nada a tratar...", com os agradecimentos
e a lavratura da ata). Extraia quem lavrou a ata no campo lavrada_por.
Fidelidade: copie titulo e descricao_completa exatamente como estão na ata, sem resumir,
reescrever, omitir trechos ou trocar palavras por sinônimos. Corrija apenas erros de
reconhecimento de caracteres, como acentos trocados ou ausentes ("reuniao", "jünior") e
números no lugar de letras ("relat6rio"). Não corrija erros de concordância ou de redação do
texto original.
Retorne APENAS o JSON.

Texto da ata:
"""

# Tipos de reunião cadastrados no banco do sistema (tabela tipos_reuniao),
# na ordem em que o sistema os lista. Conferido em 07/11/2026.
TIPOS_CADASTRADOS: List[Dict[str, Any]] = [
    {"nome": "Colegiado", "apelidos": []},
    {"nome": "Conselho Departamental", "apelidos": ["departamento", "departamental", "conselho"]},
    {"nome": "NDE", "apelidos": ["núcleo docente", "núcleo docente estruturante"]},
    {
        "nome": "Núcleo de Graduação em Sistema da Informação",
        "apelidos": ["conselho de núcleo", "núcleo de graduação"],
    },
]

COLUNAS_TABELA = [
    "Data da reunião",
    "Tipo da reunião",
    "Ordinária ou extraordinária",
    "Ordem da reunião",
    "Número do ponto de pauta",
    "Ponto de pauta",
    "Descrição completa",
]


def montar_prompt(texto_ata: str) -> str:
    """Prompt completo, montado como em _parsear_com_gemini."""
    tipos = [
        f'"{t["nome"]}"'
        + (f' (citado também como: {", ".join(t["apelidos"])})' if t.get("apelidos") else "")
        for t in TIPOS_CADASTRADOS
    ]
    prompt = PROMPT_SISTEMA.replace("{TIPOS_REUNIAO}", " ou ".join(tipos) or '""')
    return prompt + texto_ata


def parsear_resposta(raw: str) -> Dict[str, Any]:
    """Mesma leitura do sistema: remove cercas de código e aceita o bloco JSON."""
    raw = (raw or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
    raw = re.sub(r"\s*```$", "", raw, flags=re.MULTILINE)
    try:
        dados = json.loads(raw)
        if not isinstance(dados, dict):
            raise ValueError("A resposta JSON não é um objeto.")
        return dados
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", raw)
        if match:
            dados = json.loads(match.group(0))
            if not isinstance(dados, dict):
                raise ValueError("A resposta JSON não é um objeto.")
            return dados
        raise ValueError(f"Não foi possível converter a resposta da IA em JSON: {raw[:200]}")


def definir_tipo_reuniao(dados: Dict[str, Any], texto: str) -> None:
    """Mesma regra de _definir_tipo_reuniao: o cabeçalho da ata decide."""
    pela_ata = detectar_tipo_da_ata(texto, TIPOS_CADASTRADOS)
    pela_ia = detectar_tipo(dados.get("tipo_reuniao") or "", TIPOS_CADASTRADOS)
    dados["tipo_reuniao"] = pela_ata or pela_ia or ""


def _celula(valor: Any) -> str:
    texto = "" if valor is None else str(valor)
    return re.sub(r"\s+", " ", texto).strip().replace("|", "\\|")


def json_para_tabela(dados: Dict[str, Any]) -> str:
    """Uma linha por ponto de pauta, nas colunas dos gabaritos."""
    reuniao = [
        dados.get("data_reuniao"),
        dados.get("tipo_reuniao"),
        dados.get("ordinaria_extraordinaria"),
        dados.get("ordem_reuniao"),
    ]
    linhas = [
        "| " + " | ".join(COLUNAS_TABELA) + " |",
        "|" + "---|" * len(COLUNAS_TABELA),
    ]
    pontos = dados.get("pontos") or []
    if not isinstance(pontos, list):
        pontos = []
    for ponto in pontos:
        if not isinstance(ponto, dict):
            continue
        celulas = reuniao + [
            ponto.get("numero"),
            ponto.get("titulo"),
            ponto.get("descricao_completa"),
        ]
        linhas.append("| " + " | ".join(_celula(c) for c in celulas) + " |")
    return "\n".join(linhas)
