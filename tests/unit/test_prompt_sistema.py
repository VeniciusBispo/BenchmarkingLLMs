import ast
import os
from pathlib import Path

import pytest

from src.services.markdown_table import conteudo_tabela, ler_tabela
from src.services.pos_extracao import limpar_pontos
from src.services.prompt_sistema import (
    PROMPT_SISTEMA,
    definir_tipo_reuniao,
    json_para_tabela,
    montar_prompt,
    parsear_resposta,
)

# Repositório do sistema de atas ao lado deste (ou caminho em TCC_ATAS_REPO).
EXTRATOR = (
    Path(os.getenv("TCC_ATAS_REPO", Path(__file__).resolve().parents[3] / "TCC-Bruna"))
    / "backend"
    / "extrator.py"
)


def _prompt_do_sistema() -> str:
    arvore = ast.parse(EXTRATOR.read_text(encoding="utf-8"))
    for no in arvore.body:
        if isinstance(no, ast.Assign) and any(
            getattr(alvo, "id", None) == "_PROMPT" for alvo in no.targets
        ):
            return str(ast.literal_eval(no.value))
    raise AssertionError("_PROMPT não encontrado em extrator.py")


@pytest.mark.skipif(not EXTRATOR.is_file(), reason="repositório do sistema não encontrado")
def test_prompt_e_identico_ao_do_sistema():
    assert PROMPT_SISTEMA == _prompt_do_sistema()


@pytest.mark.skipif(not EXTRATOR.is_file(), reason="repositório do sistema não encontrado")
def test_limpeza_pos_extracao_e_identica_a_do_sistema():
    sistema = EXTRATOR.parent / "pos_extracao.py"
    benchmark = Path(__file__).resolve().parents[2] / "src" / "services" / "pos_extracao.py"
    assert benchmark.read_bytes() == sistema.read_bytes()


@pytest.mark.skipif(not EXTRATOR.is_file(), reason="repositório do sistema não encontrado")
@pytest.mark.parametrize(
    "no_sistema, no_benchmark",
    [("limpeza.py", "limpeza_sistema.py"), ("classificador.py", "classificador_sistema.py")],
)
def test_modulos_copiados_sao_identicos_aos_do_sistema(no_sistema, no_benchmark):
    benchmark = Path(__file__).resolve().parents[2] / "src" / "services" / no_benchmark
    assert benchmark.read_bytes() == (EXTRATOR.parent / no_sistema).read_bytes()


def test_tipo_da_reuniao_vem_do_cabecalho_da_ata():
    dados = {"tipo_reuniao": "Conselho Departamental"}
    definir_tipo_reuniao(dados, "COLEGIADO DO CURSO\nATA DA QUARTA REUNIÃO ORDINÁRIA REALIZADA EM")
    assert dados["tipo_reuniao"] == "Colegiado"


def test_limpeza_tira_prefixo_encerramento_e_corrige_caracteres():
    dados = limpar_pontos(
        {
            "pontos": [
                {
                    "numero": "1",
                    "titulo": "Lei — art. 1",
                    "descricao_completa": "Item 1. Conforme $ 3º, custo de R$ 5,00 — aprovado.",
                },
                {
                    "numero": "5",
                    "titulo": "O que ocorrer",
                    "descricao_completa": "Item 5. Sem relatos. Não havendo mais nada a tratar, o "
                    "presidente agradeceu. E eu, Fulano, lavrei a presente ata.",
                },
                {"numero": "2", "titulo": "X", "descricao_completa": "Item 3 da resolução."},
            ]
        }
    )["pontos"]
    assert dados[0]["titulo"] == "Lei – art. 1"
    assert dados[0]["descricao_completa"] == "Conforme § 3º, custo de R$ 5,00 – aprovado."
    assert dados[1]["descricao_completa"] == "Sem relatos."
    assert dados[2]["descricao_completa"] == "Item 3 da resolução."


def test_prompt_lista_os_tipos_como_o_sistema():
    prompt = montar_prompt("TEXTO")
    assert '"Colegiado" ou "Conselho Departamental" (citado também como: departamento' in prompt
    assert "{TIPOS_REUNIAO}" not in prompt
    assert prompt.endswith("Texto da ata:\nTEXTO")


def test_resposta_json_vira_tabela_dos_gabaritos():
    dados = parsear_resposta(
        '```json\n{"data_reuniao": "2024-04-10", "tipo_reuniao": "Colegiado",'
        ' "ordinaria_extraordinaria": "Ordinária", "ordem_reuniao": "Quarta",'
        ' "pontos": [{"numero": "1", "titulo": "Informes",'
        ' "descricao_completa": "Item 1. Linha\\num | dois"}]}\n```'
    )
    tabela = json_para_tabela(dados)
    cabecalho, linhas = ler_tabela(tabela)
    assert cabecalho[0] == "Data da reunião"
    assert linhas == [
        [
            "2024-04-10",
            "Colegiado",
            "Ordinária",
            "Quarta",
            "1",
            "Informes",
            "Item 1. Linha um | dois",
        ]
    ]
    assert conteudo_tabela(tabela).startswith("2024-04-10 | Colegiado")


def test_resposta_sem_json_e_rejeitada():
    with pytest.raises(ValueError):
        parsear_resposta("não é json")
