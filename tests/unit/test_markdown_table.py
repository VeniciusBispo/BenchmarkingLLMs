from src.evaluator import LLMEvaluator
from src.services.exporter import parse_markdown_table
from src.services.markdown_table import conteudo_tabela, ler_tabela

CABECALHO = "| Data | Ponto | Descrição |\n|---|---|---|\n"


def test_tabela_simples():
    cabecalho, linhas = ler_tabela(CABECALHO + "| 10/04 | Informes | Texto |\n")
    assert cabecalho == ["Data", "Ponto", "Descrição"]
    assert linhas == [["10/04", "Informes", "Texto"]]


def test_gabarito_sem_cabecalho_mantem_todas_as_linhas():
    cabecalho, linhas = ler_tabela(
        "| 10/04/2024 | Informes | A |\n| 10/04/2024 | O que ocorrer | B |"
    )
    assert cabecalho is None
    assert len(linhas) == 2


def test_linha_sem_barra_final_continua_na_seguinte():
    _, linhas = ler_tabela(
        CABECALHO + "| 10/04 | Informes | Primeira parte\nsegunda parte |\n| 11/04 | Outro | C |"
    )
    assert linhas == [
        ["10/04", "Informes", "Primeira parte segunda parte"],
        ["11/04", "Outro", "C"],
    ]


def test_barra_invertida_no_fim_continua_na_seguinte():
    _, linhas = ler_tabela(CABECALHO + "| 10/04 | Informes | Primeira \\\nsegunda \\\nterceira |")
    assert linhas == [["10/04", "Informes", "Primeira segunda terceira"]]


def test_barra_invertida_antes_da_barra_final_continua_na_seguinte():
    _, linhas = ler_tabela(CABECALHO + "| 10/04 | Informes | Primeira \\ |\nsegunda |")
    assert linhas == [["10/04", "Informes", "Primeira segunda"]]


def test_quebra_escrita_como_texto_na_celula():
    _, linhas = ler_tabela(CABECALHO + "| 10/04 | Informes | Primeira \\nsegunda<br>terceira |")
    assert linhas == [["10/04", "Informes", "Primeira segunda terceira"]]


def test_texto_depois_da_tabela_e_ignorado():
    _, linhas = ler_tabela(
        "```markdown\n" + CABECALHO + "| 10/04 | Informes | Texto |\n```\nEspero ter ajudado."
    )
    assert linhas == [["10/04", "Informes", "Texto"]]


def test_exporter_nao_perde_conteudo_de_celula_quebrada():
    df = parse_markdown_table(
        CABECALHO + "| 10/04 | Informes | Primeira\nsegunda |\n| 11/04 | Outro | C | extra |"
    )
    assert df.iloc[0, 2] == "Primeira segunda"
    assert df.iloc[1, 2] == "C | extra"


def test_levenshtein_ignora_formatacao_da_tabela():
    gabarito = "| 10/04 | Informes | Texto da ata |"
    resposta = (
        "```markdown\n"
        "| Data da reunião | Ponto | Descrição |\n"
        "| :--- | :--- | :--- |\n"
        "|   10/04  |  Informes  |   Texto da ata   |\n"
        "```"
    )
    metricas = LLMEvaluator().run_suite(resposta, gabarito)
    assert metricas["levenshtein_sim"] == 100.0
    assert metricas["is_identical"] is True
    assert metricas["levenshtein_sim_bruto"] < 100.0
    assert conteudo_tabela(resposta) == "10/04 | Informes | Texto da ata"


def test_resposta_sem_tabela_ainda_e_comparada():
    assert LLMEvaluator().run_suite("não é tabela", "| 10/04 | A |")["levenshtein_sim"] < 100.0
