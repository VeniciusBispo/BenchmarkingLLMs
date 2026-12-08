import io

import pandas as pd
import pytest
from openpyxl import load_workbook

from src.evaluator import LLMEvaluator, normalizar_texto
from src.services.exporter import gerar_excel_bytes, gerar_latex_responses

GABARITO_TABELA = (
    "| Data da reunião | Tipo da reunião | Ordinária ou extraordinária "
    "| Ordem da reunião | Número do ponto de pauta | Ponto de pauta | Descrição completa |\n"
    "|---|---|---|---|---|---|---|\n"
    "| 2025-05-14 | Conselho Departamental | Ordinária | Quinta | 1 | Informes "
    "| O chefe do departamento deu as boas-vindas e informou que a colação de grau "
    "será em 20/05/2025 às 16h no Sest Senat. |\n"
    "| 2025-05-14 | Conselho Departamental | Ordinária | Quinta | 2 "
    "| Aprovação da ata anterior | A ata foi compartilhada previamente e aprovada "
    "por unanimidade sem sugestões de alteração. |\n"
)


class TestNormalizarTexto:
    def test_remove_acentos_caixa_e_pontuacao(self):
        assert normalizar_texto("Ordinária — Edital nº 001/2025!") == "ordinaria edital no 001 2025"

    def test_string_vazia(self):
        assert normalizar_texto("") == ""


class TestLLMEvaluator:
    def setup_method(self):
        self.ev = LLMEvaluator()

    def test_chaves_retrocompativeis_e_novas(self):
        res = self.ev.run_suite(GABARITO_TABELA, GABARITO_TABELA)
        for key in (
            "levenshtein_dist",
            "levenshtein_sim",
            "levenshtein_sim_bruto",
            "cosine_sim",
            "is_identical",
            "campos_exatos_sim",
            "token_f1",
            "score_geral",
        ):
            assert key in res
        assert res["levenshtein_dist"] == 0
        assert res["levenshtein_sim"] == pytest.approx(100.0)
        assert res["campos_exatos_sim"] == pytest.approx(100.0)
        assert res["token_f1"] == pytest.approx(100.0)
        assert res["score_geral"] == pytest.approx(100.0)
        assert res["is_identical"] is True

    def test_parafrase_e_reordenacao_mantem_campos_exatos_e_token_f1_altos(self):
        gerado_literal = (
            "| Data da reunião | Tipo da reunião | Ordinária ou extraordinária "
            "| Ordem da reunião | Número do ponto de pauta | Ponto de pauta "
            "| Descrição completa |\n"
            "|---|---|---|---|---|---|---|\n"
            "| 2025-05-14 | Conselho Departamental | Ordinária | Quinta | 1 | Informes "
            "| Inicialmente, o chefe do departamento deu as boas-vindas; informou que no "
            "Sest Senat às 16h em 20/05/2025 será a colação de grau. |\n"
            "| 2025-05-14 | Conselho Departamental | Ordinária | Quinta | 2 "
            "| Aprovação da ata anterior | Sem sugestões de alteração, a ata previamente "
            "compartilhada foi aprovada por unanimidade. |\n"
        )
        res = self.ev.run_suite(gerado_literal, GABARITO_TABELA)
        assert res["campos_exatos_sim"] == pytest.approx(100.0)
        assert res["token_f1"] > res["levenshtein_sim"]
        assert res["token_f1"] > 85.0
        assert res["score_geral"] > res["levenshtein_sim"]
        assert res["score_geral"] > 85.0

    def test_robustez_ruido_ocr_em_campos_estruturados(self):
        # Variações de acento, caixa e pontuação são toleradas na normalização
        gerado_normalizavel = (
            "| Data | Tipo | Regime | Ordem | Nº | Ponto | Descrição |\n"
            "|---|---|---|---|---|---|---|\n"
            "| 2025-05-14 | conselho departamental | Ordinaria | QUINTA | 1 | Informes! "
            "| O chefe do departamento deu as boas-vindas e informou que a colação de grau "
            "será em 20/05/2025 às 16h no Sest Senat. |\n"
            "| 2025-05-14 | Conselho  Departamental | Ordinária | quinta | 2 "
            "| Aprovacao da ata anterior | A ata foi compartilhada previamente e aprovada "
            "por unanimidade sem sugestões de alteração. |\n"
        )
        res_norm = self.ev.run_suite(gerado_normalizavel, GABARITO_TABELA)
        assert res_norm["campos_exatos_sim"] == pytest.approx(100.0)

        # Ruído real de OCR em 1 de 12 células estruturadas ("Infomes" vs "Informes")
        gerado_com_typo = GABARITO_TABELA.replace("| Informes |", "| Infomes |")
        res_typo = self.ev.run_suite(gerado_com_typo, GABARITO_TABELA)
        assert res_typo["campos_exatos_sim"] == pytest.approx(11 / 12 * 100.0)
        assert res_typo["campos_exatos_sim"] < 100.0

    def test_penaliza_linha_ausente_na_tabela(self):
        gerado_incompleto = (
            "| Data da reunião | Tipo da reunião | Ordinária ou extraordinária "
            "| Ordem da reunião | Número do ponto de pauta | Ponto de pauta "
            "| Descrição completa |\n"
            "|---|---|---|---|---|---|---|\n"
            "| 2025-05-14 | Conselho Departamental | Ordinária | Quinta | 1 | Informes "
            "| O chefe do departamento deu as boas-vindas e informou que a colação de grau "
            "será em 20/05/2025 às 16h no Sest Senat. |\n"
        )
        res = self.ev.run_suite(gerado_incompleto, GABARITO_TABELA)
        assert res["campos_exatos_sim"] == pytest.approx(50.0)
        assert res["token_f1"] < 90.0
        assert res["score_geral"] < 80.0

    def test_fallback_entradas_nao_tabela(self):
        res_texto = self.ev.run_suite(
            "A ata foi aprovada por unanimidade sem alterações.",
            "Sem alterações, a ata foi aprovada por unanimidade.",
        )
        assert res_texto["campos_exatos_sim"] is None
        assert res_texto["token_f1"] == pytest.approx(100.0)
        assert res_texto["score_geral"] > res_texto["levenshtein_sim"]

    def test_fallback_resposta_sem_tabela_contra_gabarito_tabela(self):
        res = self.ev.run_suite("Resposta em texto corrido sem tabela", GABARITO_TABELA)
        assert res["campos_exatos_sim"] == pytest.approx(0.0)
        assert 0.0 <= res["token_f1"] <= 100.0
        assert 0.0 <= res["score_geral"] <= 100.0

    def test_entradas_vazias(self):
        res = self.ev.run_suite("", "")
        assert res["campos_exatos_sim"] is None
        assert res["token_f1"] == pytest.approx(100.0)
        assert res["levenshtein_sim"] == pytest.approx(100.0)


class TestExporterNewMetrics:
    def test_excel_e_latex_incluem_novas_metricas(self):
        df = pd.DataFrame(
            [
                {
                    "Arquivo": "ata.pdf",
                    "OCR": "Tesseract",
                    "Modelo": "groq/openai/gpt-oss-120b",
                    "Score Geral (%)": 89.39,
                    "Campos Exatos (%)": 97.22,
                    "Token F1 (%)": 84.58,
                    "Levenshtein Sim (%)": 67.35,
                    "Levenshtein Bruto (%)": 69.18,
                    "Cosseno Sim": 0.93,
                    "Custo (USD)": 0.0,
                    "Latência (s)": 9.78,
                    "LaTeX Válido": "Sim",
                    "Status": "Sucesso",
                    "Resultado": GABARITO_TABELA,
                },
                {
                    "Arquivo": "ata.pdf",
                    "OCR": "PaddleOCR",
                    "Modelo": "groq/openai/gpt-oss-120b",
                    "Score Geral (%)": 91.10,
                    "Campos Exatos (%)": 100.0,
                    "Token F1 (%)": 86.20,
                    "Levenshtein Sim (%)": 70.0,
                    "Levenshtein Bruto (%)": 71.0,
                    "Cosseno Sim": 0.94,
                    "Custo (USD)": 0.0,
                    "Latência (s)": 9.10,
                    "LaTeX Válido": "Sim",
                    "Status": "Sucesso",
                    "Resultado": GABARITO_TABELA,
                },
            ]
        )

        excel_bytes = gerar_excel_bytes(df)
        wb = load_workbook(io.BytesIO(excel_bytes))
        ws_resumo = wb["Resumo Geral"]
        headers = [
            ws_resumo.cell(row=1, column=c).value for c in range(1, ws_resumo.max_column + 1)
        ]
        assert "Score Geral (%)" in headers
        assert "Campos Exatos (%)" in headers
        assert "Token F1 (%)" in headers

        ws_ocr = wb["Comparativo OCR"]
        ocr_headers = [ws_ocr.cell(row=1, column=c).value for c in range(1, ws_ocr.max_column + 1)]
        assert "Score Geral médio (%)" in ocr_headers
        assert "Campos Exatos médio (%)" in ocr_headers
        assert "Token F1 médio (%)" in ocr_headers

        latex = gerar_latex_responses(df)
        assert "Score Geral:" in latex
        assert "Campos Exatos (Estruturado):" in latex
        assert "Token F1:" in latex

    def test_exporter_retrocompativel_sem_novas_colunas(self):
        df_legado = pd.DataFrame(
            [
                {
                    "Arquivo": "ata.pdf",
                    "OCR": "Tesseract",
                    "Modelo": "groq/qwen/qwen3.8-27b",
                    "Levenshtein Sim (%)": 67.28,
                    "Levenshtein Bruto (%)": 69.11,
                    "Cosseno Sim": 0.93,
                    "Custo (USD)": 0.0,
                    "Latência (s)": 4.86,
                    "LaTeX Válido": "Sim",
                    "Status": "Sucesso",
                    "Resultado": GABARITO_TABELA,
                },
            ]
        )
        excel_bytes = gerar_excel_bytes(df_legado)
        assert len(excel_bytes) > 0
        latex = gerar_latex_responses(df_legado)
        assert "Similaridade Levenshtein:" in latex
