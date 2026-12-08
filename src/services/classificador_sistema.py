# -*- coding: utf-8 -*-
"""
Classificador de intenções por pontuação (sem LLM).

Este módulo é usado como FALLBACK quando a LLM (Groq) falha ou está indisponível.
Classifica a intenção da pergunta do usuário de forma determinística.

Cada intenção recebe uma pontuação baseada em múltiplos sinais:
- Palavras-chave encontradas na pergunta (keywords)
- Padrões regex (patterns)
- Contexto dos filtros ativos no frontend
- Presença de entidades como datas e tipos de reunião

A intenção com maior pontuação vence.
"""

from __future__ import annotations

import re  # Expressões regulares para padrões de texto
import unicodedata  # Para remover acentos na normalização

# =====================================================================
# Normalização de texto
# =====================================================================


def normalizar(texto: str) -> str:
    """Remove acentos e converte para lowercase."""
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    return sem_acento.lower().strip()


# =====================================================================
# Detecção de entidades
# =====================================================================

# Mapeamento de nomes de meses em português para números de dois dígitos
MESES = {
    "janeiro": "01",
    "fevereiro": "02",
    "março": "03",
    "marco": "03",
    "abril": "04",
    "maio": "05",
    "junho": "06",
    "julho": "07",
    "agosto": "08",
    "setembro": "09",
    "outubro": "10",
    "novembro": "11",
    "dezembro": "12",
}


def detectar_data(pergunta: str) -> str | None:
    """Tenta extrair uma data da pergunta."""
    # dd/mm/aaaa ou dd-mm-aaaa
    m = re.search(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})", pergunta)
    if m:
        return f"{m.group(1)}/{m.group(2)}/{m.group(3)}"

    # "maio de 2025", "março 2025", "em maio/2025"
    lower = pergunta.lower()
    for nome, num in MESES.items():
        m = re.search(rf"{nome}\s*(?:de\s+|/)?(\d{{4}})", lower)
        if m:
            return f"01/{num}/{m.group(1)}"

    # Apenas ano: "em 2025", "de 2025"
    m = re.search(r"(?:em|de|ano)\s+(\d{4})", lower)
    if m:
        return f"01/01/{m.group(1)}"

    return None


def obter_tipos_cadastrados() -> list[dict]:
    """Tipos de reunião do banco, [{nome, apelidos}], cadastrados pelo admin.
    Lista vazia se o banco estiver indisponível (o classificador é o fallback
    do chat e não pode quebrar por isso)."""
    try:
        from backend.db import (
            tipos_reuniao_cadastrados,
        )  # import tardio: módulo sem dependência de banco

        return list(tipos_reuniao_cadastrados())
    except Exception:
        return []


def _termos_dos_tipos(tipos_cadastrados: list[dict]) -> list[tuple[str, str]]:
    """[(termo normalizado, nome do tipo)] com nomes e apelidos cadastrados."""
    termos = []
    for t in tipos_cadastrados:
        for termo in [t["nome"], *(t.get("apelidos") or [])]:
            termo_norm = " ".join(normalizar(termo).split())
            if termo_norm:
                termos.append((termo_norm, t["nome"]))
    return termos


def _ocorrencias(texto_norm: str, termos: list[tuple[str, str]]) -> list[tuple[int, int, str]]:
    """(posição, tamanho, nome) de cada ocorrência de cada termo como
    palavra(s) inteira(s), o que evita 'nde' dentro de 'onde'."""
    achados = []
    for termo, nome in termos:
        for m in re.finditer(rf"\b{re.escape(termo)}\b", texto_norm):
            achados.append((m.start(), len(termo), nome))
    return achados


def _texto_comparavel(texto: str) -> str:
    # Quebras de linha viram espaço: em PDF o nome do órgão pode vir partido
    return re.sub(r"\s+", " ", normalizar(texto or ""))


def detectar_tipo(pergunta: str, tipos_cadastrados: list[dict] | None = None) -> str | None:
    """Tipo de reunião citado num texto curto (pergunta do chat, resposta da
    IA, código do nome de arquivo); retorna o nome cadastrado.

    Nomes e apelidos vêm exclusivamente do cadastro do admin. O termo mais
    longo vence ("conselho de núcleo" antes de "conselho").
    """
    if tipos_cadastrados is None:
        tipos_cadastrados = obter_tipos_cadastrados()
    achados = _ocorrencias(_texto_comparavel(pergunta), _termos_dos_tipos(tipos_cadastrados))
    return max(achados, key=lambda a: (a[1], -a[0]))[2] if achados else None


# O título começa em "ATA DA/DO" no início do documento e termina onde começa
# a data ou o corpo; depois vêm pauta e corpo, que citam outros órgãos
# ("2. Reestruturação do Núcleo Docente Estruturante", "na sala do Departamento").
_RE_INICIO_TITULO = re.compile(r"\bata d[ao]\b")
_RE_FIM_TITULO = re.compile(r"\b(?:realizad[ao]|referencias?|aos|as)\b")
_LIMITE_INICIO_TITULO = 1500
_LIMITE_TITULO = 250


def detectar_tipo_da_ata(texto: str, tipos_cadastrados: list[dict] | None = None) -> str | None:
    """Tipo de reunião de uma ata, entre os cadastrados pelo admin:

    1. pelo próprio título, quando ele cita o órgão ("ATA DA 9ª REUNIÃO
       ORDINÁRIA ... DO CONSELHO DE NÚCLEO ...") — vale o primeiro citado;
    2. senão, pelo cabeçalho institucional acima do título — vale o órgão
       mais próximo do título ("... DEPARTAMENTO DE SISTEMAS DE INFORMAÇÃO
       NÚCLEO DOCENTE ESTRUTURANTE | ATA DA ...").
    """
    if tipos_cadastrados is None:
        tipos_cadastrados = obter_tipos_cadastrados()
    termos = _termos_dos_tipos(tipos_cadastrados)
    norm = _texto_comparavel(texto)
    # Algumas atas não têm "ATA DA" ("PRIMEIRA REUNIÃO EXTRAORDINÁRIA REALIZADA ...")
    m = _RE_INICIO_TITULO.search(norm[:_LIMITE_INICIO_TITULO]) or re.search(
        r"\breuniao\b", norm[:_LIMITE_INICIO_TITULO]
    )
    if not m:
        return None
    resto = norm[m.end() : m.end() + _LIMITE_TITULO]
    fim = _RE_FIM_TITULO.search(resto)
    titulo = resto[: fim.start()] if fim else resto
    no_titulo = _ocorrencias(titulo, termos)
    if no_titulo:
        return min(no_titulo, key=lambda a: (a[0], -a[1]))[2]
    no_cabecalho = _ocorrencias(norm[: m.start()], termos)
    if no_cabecalho:
        return max(no_cabecalho, key=lambda a: (a[0] + a[1], a[1]))[2]
    return None


def detectar_ordinaria_extraordinaria(pergunta: str) -> str | None:
    """Detecta se pergunta menciona ordinária ou extraordinária."""
    lower = normalizar(pergunta)
    if "extraordinari" in lower:
        return "Extraordinária"
    if "ordinari" in lower:
        return "Ordinária"
    return None


# =====================================================================
# Sistema de pontuação por intenção
# =====================================================================

# Cada intenção tem:
# - keywords: palavras que somam pontos (peso, [lista])
# - patterns: regex que somam pontos (peso, regex)
# - negative: palavras que REMOVEM pontos (evita confusão entre intenções)

INTENCOES = {
    "contar_pontos": {
        "keywords": [
            (5, ["quantos pontos", "quantas pautas", "numero de pontos", "quantidade de pontos"]),
            (4, ["quantos itens", "quantos assuntos", "quantos temas", "quantos topicos"]),
            (3, ["total de pontos", "teve quantos", "foram quantos pontos"]),
            (2, ["quantos", "quantidade"]),
            (2, ["pontos de pauta", "pontos", "pautas", "itens da pauta"]),
        ],
        "patterns": [
            (5, r"quant[oa]s?\s+(?:pontos|pautas|itens|assuntos|temas)"),
            (4, r"(?:numero|quantidade|total)\s+(?:de\s+)?(?:pontos|pautas|itens)"),
            (3, r"(?:teve|existir?a?m?|houve|tem)\s+quant[oa]s?\s+(?:pontos|itens|pautas)"),
            (3, r"quant[oa]s?.*(?:pauta|ponto|item|assunto|topico)"),
        ],
        "negative": ["reuniões", "reuniao", "reunioes"],
    },
    "contar_reunioes": {
        "keywords": [
            (
                5,
                [
                    "quantas reunioes",
                    "quantas reuniões",
                    "numero de reunioes",
                    "quantidade de reunioes",
                ],
            ),
            (3, ["total de reunioes", "total de reuniões"]),
            (2, ["quantas", "quantos"]),
        ],
        "patterns": [
            (5, r"quant[oa]s?\s+reuni[oõ][ea]?s?"),
            (4, r"(?:numero|quantidade|total)\s+(?:de\s+)?reuni[oõ]"),
            (3, r"(?:teve|existir?a?m?|houve|tem)\s+quant[oa]s?\s+reuni"),
        ],
        "negative": ["pontos", "pauta", "ponto"],
    },
    "listar_reunioes": {
        "keywords": [
            (
                5,
                [
                    "listar reunioes",
                    "liste as reunioes",
                    "quais reunioes",
                    "quais foram as reunioes",
                ],
            ),
            (4, ["mostrar reuniões", "exibir reuniões", "mostre as reuniões"]),
            (
                3,
                [
                    "reunioes houve",
                    "reunioes ocorreram",
                    "reunioes aconteceram",
                    "reunioes realizadas",
                ],
            ),
            (2, ["reuniões", "reunioes"]),
        ],
        "patterns": [
            (5, r"(?:list[ae]r?|mostr[ae]r?|exib[aei]r?|quais)\s+(?:as\s+)?reuni[oõ]"),
            (4, r"reuni[oõ][ea]?s?\s+(?:houve|ocorr|acontec|realiz|tiver|foram)"),
            (3, r"(?:quais|que)\s+(?:foram\s+)?(?:as\s+)?reuni[oõ]"),
        ],
        "negative": ["quantas", "quantos", "pontos"],
    },
    "listar_pontos": {
        "keywords": [
            (5, ["quais pontos", "quais foram os pontos", "liste os pontos", "listar pontos"]),
            (5, ["quais pautas", "quais os assuntos", "o que foi discutido", "o que discutiram"]),
            (5, ["quais temas", "quais topicos", "assuntos tratados", "assuntos discutidos"]),
            (4, ["pontos discutidos", "pontos tratados", "pontos abordados", "pontos da reuniao"]),
            (4, ["pautas discutidas", "temas abordados", "assuntos da reuniao"]),
            (3, ["o que trataram", "sobre o que", "do que falaram", "do que trataram"]),
            (3, ["o que aconteceu", "o que ocorreu", "o que foi tratado", "o que foi abordado"]),
            (2, ["pontos", "pautas", "assuntos", "temas", "itens"]),
        ],
        "patterns": [
            (
                5,
                r"(?:quais|liste|mostre|exib[ae])\s+(?:[oa]s?\s+)?"
                r"(?:pontos|pautas|assuntos|temas|itens)",
            ),
            (
                5,
                r"o\s+que\s+(?:foi|foram|era)\s+(?:discutido|tratado|abordado|debatido|deliberado)",
            ),
            (4, r"(?:pontos|assuntos|temas|pautas)\s+(?:discutido|tratado|abordado|da\s+reuni)"),
            (
                4,
                r"(?:sobre|acerca)\s+(?:o\s+)?que\s+(?:foi|foram|se)\s+"
                r"(?:discuti|falou|trat|debat)",
            ),
            (3, r"(?:me\s+)?(?:diga|fale|conte|informe).*(?:pontos|pautas|assuntos|temas)"),
            (3, r"(?:quais|que)\s+(?:foram\s+)?(?:os\s+)?(?:assuntos|temas|topicos)"),
        ],
        "negative": ["quantos", "quantas"],
    },
    "presenca": {
        "keywords": [
            (5, ["quem participou", "quem esteve presente", "quem estava presente"]),
            (
                5,
                [
                    "quem faltou",
                    "quem estava ausente",
                    "quem nao compareceu",
                    "quem não compareceu",
                ],
            ),
            (5, ["lista de presença", "lista de presenca"]),
            (4, ["presentes na reuniao", "ausentes na reuniao", "membros presentes"]),
            (4, ["quem compareceu", "quem foi", "quem veio", "quem apareceu"]),
            (3, ["presentes", "ausentes", "presença", "presenca"]),
            (3, ["participantes", "membros", "quem estava"]),
            (2, ["participou", "compareceu", "faltou"]),
        ],
        "patterns": [
            (5, r"quem\s+(?:particip|esteve|estava|comparec|foi|veio|falt)"),
            (4, r"(?:lista|relacao|relação)\s+(?:de\s+)?(?:presen[cç]a|ausentes|presentes)"),
            (4, r"(?:presentes|ausentes|participantes)\s+(?:na|da|dessa?)\s+reuni"),
            (
                3,
                r"(?:quais|que)\s+(?:membros|professores|docentes|pessoas)\s+"
                r"(?:particip|estav|compar)",
            ),
        ],
        "negative": [],
    },
    "presidente": {
        "keywords": [
            (
                5,
                [
                    "quem presidiu",
                    "quem foi o presidente",
                    "presidente da sessao",
                    "presidente da sessão",
                ],
            ),
            (4, ["quem conduziu", "quem liderou", "presidida por", "presidiu a reuniao"]),
            (3, ["presidente", "presidiu"]),
        ],
        "patterns": [
            (5, r"quem\s+(?:presidiu|conduziu|liderou|coordenou)"),
            (5, r"(?:presidente|coordenador)\s+(?:da|dessa?)\s+(?:reuni|sess)"),
            (4, r"quem\s+(?:foi|era|é)\s+(?:o\s+)?(?:presidente|coordenador)"),
        ],
        "negative": [],
    },
    "decisoes": {
        "keywords": [
            (5, ["o que foi decidido", "o que decidiram", "quais decisoes", "quais decisões"]),
            (5, ["o que foi aprovado", "o que aprovaram", "o que foi deliberado"]),
            (4, ["decisoes tomadas", "resultados da reuniao", "deliberações"]),
            (4, ["foi aprovado", "foi reprovado", "foi deferido", "foi indeferido"]),
            (3, ["aprovaram", "decidiram", "deliberaram", "votaram"]),
            (2, ["decisao", "decisão", "deliberação", "aprovação", "resultado"]),
        ],
        "patterns": [
            (5, r"o\s+que\s+(?:foi|foram)\s+(?:decidido|aprovado|deliberado|votado|rejeitado)"),
            (
                5,
                r"(?:quais|que)\s+(?:foram\s+)?(?:as\s+)?"
                r"(?:decis[oõ]|delibera[cç][oõ]|aprova[cç][oõ])",
            ),
            (4, r"(?:resultado|desfecho|encaminhamento)\s+(?:da|das|dessa?)"),
            (3, r"(?:aprovaram|decidiram|deliberaram|votaram|deferiram)"),
        ],
        "negative": [],
    },
    "pontos_por_data": {
        "keywords": [
            (3, ["reuniao do dia", "reunião do dia", "reuniao de", "reunião de"]),
            (2, ["no dia", "na data", "em janeiro", "em fevereiro", "em março", "em abril"]),
            (2, ["em maio", "em junho", "em julho", "em agosto", "em setembro"]),
            (2, ["em outubro", "em novembro", "em dezembro"]),
        ],
        "patterns": [
            (3, r"(?:reuni[aã]o|ata)\s+(?:do\s+dia|de|realizada\s+em)"),
            (2, r"\d{1,2}[/\-]\d{1,2}[/\-]\d{4}"),
        ],
        "negative": [],
        "requires_date": True,
    },
    # Pontuada em classificar_intencao a partir dos nomes/apelidos do tipo
    # detectado (cadastrados pelo admin), não de palavras fixas aqui.
    "pontos_por_tipo": {
        "keywords": [],
        "patterns": [],
        "negative": [],
        "requires_tipo": True,
    },
    "busca_texto": {
        "keywords": [],
        "patterns": [],
        "negative": [],
        "base_score": 1,  # fallback sempre tem 1 ponto (só vence se nada mais pontuou)
    },
}


# =====================================================================
# Classificação principal
# =====================================================================


def calcular_pontuacao(pergunta: str, intencao_config: dict) -> int:
    """Calcula a pontuação de uma intenção para uma dada pergunta."""
    lower = normalizar(pergunta)
    score = intencao_config.get("base_score", 0)

    # Pontua keywords encontradas
    for peso, keywords in intencao_config.get("keywords", []):
        for kw in keywords:
            if normalizar(kw) in lower:
                score += peso
                break  # Só conta uma vez por grupo de peso

    # Pontua padrões regex
    for peso, pattern in intencao_config.get("patterns", []):
        if re.search(pattern, lower):
            score += peso

    # Penaliza se tem palavras negativas (para diferenciar intenções similares)
    for neg in intencao_config.get("negative", []):
        if normalizar(neg) in lower:
            score -= 2

    return int(score)


def classificar_intencao(pergunta: str, filtros: dict | None = None) -> dict:
    """
    Classifica a intenção do usuário usando pontuação.

    Args:
        pergunta: texto da pergunta do usuário
        filtros: filtros ativos no frontend (para inferir contexto)

    Returns:
        dict com 'intencao' e metadados relevantes (data, tipo, ord_extra)
    """
    norm = normalizar(pergunta)

    # Extrair entidades da pergunta
    data = detectar_data(pergunta)
    tipo = detectar_tipo(pergunta)
    ord_extra = detectar_ordinaria_extraordinaria(pergunta)

    # Calcular pontuação de cada intenção
    scores = {}
    for nome, config in INTENCOES.items():
        score = calcular_pontuacao(pergunta, config)

        # Requisitos obrigatórios: se a intenção requer data/tipo mas não tem, zera
        if config.get("requires_date") and not data:
            score = 0
        if config.get("requires_tipo") and not tipo:
            score = 0

        scores[nome] = score

    # "reunião/ata/sessão do <tipo>" (6) ou "no/do <tipo>" (2), com o nome ou
    # qualquer apelido do tipo detectado, como cadastrados pelo admin.
    if tipo:
        termos = [t for t, nome in _termos_dos_tipos(obter_tipos_cadastrados()) if nome == tipo]
        alternativas = "|".join(re.escape(t) for t in sorted(termos, key=len, reverse=True))
        norm_espacos = _texto_comparavel(pergunta)
        if alternativas and re.search(
            rf"\b(?:reuni\w*|atas?|sess\w*)\s+(?:do|da|de|dos|das)\s+(?:{alternativas})\b",
            norm_espacos,
        ):
            scores["pontos_por_tipo"] += 6
        elif alternativas and re.search(rf"\b(?:no|na|do|da)\s+(?:{alternativas})\b", norm_espacos):
            scores["pontos_por_tipo"] += 2

    # === Boost por contexto dos filtros ===
    # Se o frontend tem filtros muito específicos (1 reunião), boost em intenções que fazem sentido
    if filtros:
        tem_filtro_especifico = (
            filtros.get("data_inicio")
            and filtros.get("data_fim")
            and filtros["data_inicio"] == filtros["data_fim"]
        ) or (filtros.get("data_inicio") and filtros.get("data_fim"))
        tem_tipo = bool(filtros.get("tipo_reuniao"))
        tem_keyword = bool(filtros.get("keyword"))

        # Se tem filtro de data/tipo/keyword e a pergunta é sobre pontos/presença/decisões, boost
        if tem_filtro_especifico or tem_tipo or tem_keyword:
            # Perguntas genéricas que em contexto filtrado significam "dessa reunião"
            generico_sobre_conteudo = bool(
                re.search(
                    r"(o que|quais|sobre|conte|fale|diga|mostre|existir?a?m?|houve|teve|quant)",
                    norm,
                )
            )
            if generico_sobre_conteudo:
                # Boost para intenções de conteúdo da reunião
                scores["listar_pontos"] += 3
                scores["contar_pontos"] += 2

            # "nessa reunião", "dessa reunião", "na reunião" → claramente sobre a reunião filtrada
            if re.search(r"(nessa|dessa|na|da|esta|nesta)\s+reuni", norm):
                scores["listar_pontos"] += 4
                scores["contar_pontos"] += 3
                scores["presenca"] += 3

    # === Selecionar intenção vencedora ===
    melhor = max(scores, key=lambda k: scores[k])
    melhor_score = scores[melhor]

    # Se score é 0 ou muito baixo, fallback para busca por texto
    if melhor_score <= 1:
        melhor = "busca_texto"

    # Montar resultado com metadados
    resultado = {"intencao": melhor, "score": melhor_score, "scores_debug": scores}

    # Adicionar entidades detectadas
    if data:
        resultado["data"] = data
    if tipo:
        resultado["tipo"] = tipo
    if ord_extra:
        resultado["ord_extra"] = ord_extra

    return resultado
