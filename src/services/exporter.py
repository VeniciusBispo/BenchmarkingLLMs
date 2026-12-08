import io
import math
import re
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from src.services.markdown_table import ler_tabela

_ABA_INVALIDO = re.compile(r"[\[\]:*?/\\]")
_SIGLA_OCR = {"PaddleOCR": "Paddle", "Tesseract": "Tess"}


def _preenchido(value) -> bool:
    return (
        value is not None and not (isinstance(value, float) and math.isnan(value)) and value != ""
    )


def _nome_aba(row, usados: set) -> str:
    """Nome de aba único (Excel: até 31 caracteres) identificando ata, OCR e modelo."""
    partes = []
    arquivo = row.get("Arquivo")
    if _preenchido(arquivo):
        partes.append(Path(str(arquivo)).stem.split("_")[-1])
    ocr = row.get("OCR")
    if _preenchido(ocr):
        partes.append(_SIGLA_OCR.get(str(ocr), str(ocr)))
    partes.append(str(row["Modelo"]).split("/")[-1])
    base = _ABA_INVALIDO.sub("_", " ".join(partes))[:31]
    nome, n = base, 2
    while nome.lower() in {u.lower() for u in usados}:
        sufixo = f" ({n})"
        nome = base[: 31 - len(sufixo)] + sufixo
        n += 1
    usados.add(nome)
    return nome


def _escrever_comparativo_ocr(wb, df: pd.DataFrame, header_fill, header_font, border) -> None:
    """Média por modelo e motor de OCR, só com as execuções bem-sucedidas."""
    if "OCR" not in df.columns or df["OCR"].dropna().nunique() < 2:
        return
    ok = df[df["Status"] == "Sucesso"] if "Status" in df.columns else df
    if ok.empty:
        return
    agg_spec = {
        "execucoes": ("Levenshtein Sim (%)", "size"),
        "lev": ("Levenshtein Sim (%)", "mean"),
        "cos": ("Cosseno Sim", "mean"),
        "lat": ("Latência (s)", "mean"),
    }
    tem_novas = all(
        col in ok.columns for col in ("Score Geral (%)", "Campos Exatos (%)", "Token F1 (%)")
    )
    if tem_novas:
        agg_spec["score"] = ("Score Geral (%)", "mean")
        agg_spec["campos"] = ("Campos Exatos (%)", "mean")
        agg_spec["token_f1"] = ("Token F1 (%)", "mean")

    tabela = ok.groupby(["Modelo", "OCR"]).agg(**agg_spec).reset_index()
    ws = wb.create_sheet(title="Comparativo OCR", index=1)
    if tem_novas:
        cabecalho = [
            "Modelo",
            "OCR",
            "Execuções com sucesso",
            "Score Geral médio (%)",
            "Campos Exatos médio (%)",
            "Token F1 médio (%)",
            "Levenshtein médio (%)",
            "Cosseno médio",
            "Latência média (s)",
        ]
    else:
        cabecalho = [
            "Modelo",
            "OCR",
            "Execuções com sucesso",
            "Levenshtein médio (%)",
            "Cosseno médio",
            "Latência média (s)",
        ]
    for c, titulo in enumerate(cabecalho, 1):
        cell = ws.cell(row=1, column=c, value=titulo)
        cell.fill, cell.font, cell.border = header_fill, header_font, border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r, (_, linha) in enumerate(tabela.iterrows(), 2):
        if tem_novas:
            valores = [
                linha["Modelo"],
                linha["OCR"],
                int(linha["execucoes"]),
                round(linha["score"], 2) if _preenchido(linha["score"]) else "N/A",
                round(linha["campos"], 2) if _preenchido(linha["campos"]) else "N/A",
                round(linha["token_f1"], 2) if _preenchido(linha["token_f1"]) else "N/A",
                round(linha["lev"], 2),
                round(linha["cos"], 3),
                round(linha["lat"], 2),
            ]
        else:
            valores = [
                linha["Modelo"],
                linha["OCR"],
                int(linha["execucoes"]),
                round(linha["lev"], 2),
                round(linha["cos"], 3),
                round(linha["lat"], 2),
            ]
        for c, valor in enumerate(valores, 1):
            ws.cell(row=r, column=c, value=valor).border = border
    ws.column_dimensions["A"].width = 30
    cols_width = (
        ["B", "C", "D", "E", "F", "G", "H", "I"] if tem_novas else ["B", "C", "D", "E", "F"]
    )
    for col in cols_width:
        ws.column_dimensions[col].width = 20


def parse_markdown_table(markdown_text: str) -> pd.DataFrame:
    """Converte uma tabela em Markdown para um DataFrame do Pandas."""
    headers, table_rows = ler_tabela(markdown_text)
    if headers is None and table_rows:
        headers, table_rows = table_rows[0], table_rows[1:]
    if not headers or not table_rows:
        return pd.DataFrame()

    rows = []
    for row_cells in table_rows:
        if len(row_cells) < len(headers):
            row_cells = row_cells + [""] * (len(headers) - len(row_cells))
        elif len(row_cells) > len(headers):
            # Barra no meio do texto não pode descartar o restante da célula.
            ultima = len(headers) - 1
            row_cells = row_cells[:ultima] + [" | ".join(row_cells[ultima:])]
        rows.append(row_cells)

    return pd.DataFrame(rows, columns=headers)


def escape_latex(text: str) -> str:
    """Escapa caracteres especiais do LaTeX."""
    if not isinstance(text, str):
        return str(text)
    replacements = {
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "\\": r"\textbackslash{}",
    }
    regex = re.compile(
        "|".join(re.escape(key) for key in sorted(replacements.keys(), key=len, reverse=True))
    )
    return regex.sub(lambda match: replacements[match.group()], text)


def gerar_latex_responses(df: pd.DataFrame) -> str:
    latex_content = r"""\documentclass{article}
\usepackage[utf-8]{inputenc}
\usepackage[portuguese]{babel}
\usepackage{xcolor}
\usepackage{listings}
\usepackage{hyperref}
\usepackage{booktabs}
\usepackage{longtable}
\usepackage[margin=1in]{geometry}

\title{Respostas Extraídas - Benchmarking de LLMs}
\author{LLM Benchmarking Pro}
\date{\today}

\begin{document}
\maketitle
\tableofcontents
\newpage
"""
    for idx, (_, row) in enumerate(df.iterrows(), 1):
        modelo = row["Modelo"]
        resultado = row.get("Resultado", "")
        origem = " -- ".join(str(v) for v in (row.get("OCR"), row.get("Arquivo")) if _preenchido(v))
        titulo = f"{modelo} ({origem})" if origem else modelo

        latex_content += f"\\section{{{idx}. {escape_latex(titulo)}}}\n\n"
        latex_content += r"""\subsection*{Métricas de Performance}
\begin{itemize}
"""
        score_geral = row.get("Score Geral (%)")
        campos_exatos = row.get("Campos Exatos (%)")
        token_f1 = row.get("Token F1 (%)")
        if _preenchido(score_geral):
            latex_content += f"    \\item \\textbf{{Score Geral:}} {score_geral}\\%\n"
        if _preenchido(campos_exatos):
            latex_content += (
                f"    \\item \\textbf{{Campos Exatos (Estruturado):}} {campos_exatos}\\%\n"
            )
        if _preenchido(token_f1):
            latex_content += f"    \\item \\textbf{{Token F1:}} {token_f1}\\%\n"
        lev_val = row.get("Levenshtein Sim (%)", "N/A")
        cos_val = row.get("Cosseno Sim", "N/A")
        latex_content += f"    \\item \\textbf{{Similaridade Levenshtein:}} {lev_val}\\%\n"
        latex_content += f"    \\item \\textbf{{Similaridade Cosseno:}} {cos_val}\n"
        latex_content += f"    \\item \\textbf{{Custo (USD):}} \\${row.get('Custo (USD)', 0):.6f}\n"
        latex_content += f"    \\item \\textbf{{Latência (s):}} {row.get('Latência (s)', 'N/A')}s\n"
        latex_content += f"    \\item \\textbf{{LaTeX Válido:}} {row.get('LaTeX Válido', 'N/A')}\n"
        latex_content += r"""\end{itemize}

\subsection*{Dados Extraídos da ATA}
"""
        table_df = parse_markdown_table(resultado)
        if not table_df.empty:
            latex_content += (
                r"\begin{longtable}{|p{1.8cm}|p{2cm}|p{1.8cm}|p{1.8cm}|c|p{3.2cm}|p{4.5cm}|}"
                + "\n"
                + r"\hline"
                + "\n"
                + r"\textbf{Data} & \textbf{Tipo} & \textbf{Regime} & \textbf{Ordem}"
                + r" & \textbf{Nº} & \textbf{Ponto de Pauta} & \textbf{Descrição do Ponto}"
                + r" \\ \hline"
                + "\n"
                + r"\endhead"
                + "\n"
            )
            for _, r_data in table_df.iterrows():
                row_vals = [escape_latex(val) for val in r_data.values]
                while len(row_vals) < 7:
                    row_vals.append("")
                row_vals = row_vals[:7]
                latex_content += " & ".join(row_vals) + " \\\\ \\hline\n"
            latex_content += r"\end{longtable}" + "\n\n"
        else:
            latex_content += (
                r"""\begin{lstlisting}
"""
                + resultado
                + r"""
\end{lstlisting}
"""
            )
        latex_content += "\\newpage\n"

    latex_content += r"\end{document}"
    return latex_content


def gerar_excel_bytes(df: pd.DataFrame) -> bytes:
    wb = Workbook()
    ws_resumo = wb.active
    ws_resumo.title = "Resumo Geral"

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    resumo_headers = [
        "Arquivo",
        "OCR",
        "Modelo",
        "Score Geral (%)",
        "Campos Exatos (%)",
        "Token F1 (%)",
        "Similaridade Levenshtein (%)",
        "Levenshtein Bruto (%)",
        "Similaridade Cosseno",
        "Custo (USD)",
        "Latência (s)",
        "LaTeX Válido",
        "Status",
    ]
    resumo_keys = [
        "Arquivo",
        "OCR",
        "Modelo",
        "Score Geral (%)",
        "Campos Exatos (%)",
        "Token F1 (%)",
        "Levenshtein Sim (%)",
        "Levenshtein Bruto (%)",
        "Cosseno Sim",
        "Custo (USD)",
        "Latência (s)",
        "LaTeX Válido",
        "Status",
    ]

    for col_idx, header in enumerate(resumo_headers, 1):
        cell = ws_resumo.cell(row=1, column=col_idx)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for row_idx, (_, row) in enumerate(df.iterrows(), 2):
        for col_idx, key in enumerate(resumo_keys, 1):
            value = row.get(key, "N/A")
            cell = ws_resumo.cell(row=row_idx, column=col_idx)
            cell.value = value if _preenchido(value) else "N/A"
            cell.border = border
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

    ws_resumo.column_dimensions["A"].width = 30
    ws_resumo.column_dimensions["C"].width = 30
    for col in ["B", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M"]:
        ws_resumo.column_dimensions[col].width = 18

    _escrever_comparativo_ocr(wb, df, header_fill, header_font, border)

    # Planilhas Individuais com o Markdown parseado
    usados = set(wb.sheetnames)
    for _, row in df.iterrows():
        resultado = row.get("Resultado", "")
        table_df = parse_markdown_table(resultado)
        if not table_df.empty:
            ws_mod = wb.create_sheet(title=_nome_aba(row, usados))
            for c_idx, col_name in enumerate(table_df.columns, 1):
                cell = ws_mod.cell(row=1, column=c_idx)
                cell.value = col_name
                cell.fill = PatternFill(start_color="3B82F6", end_color="3B82F6", fill_type="solid")
                cell.font = Font(bold=True, color="FFFFFF")
                cell.border = border
            for r_idx, (_, r_data) in enumerate(table_df.iterrows(), 2):
                for c_idx, val in enumerate(r_data.values, 1):
                    cell = ws_mod.cell(row=r_idx, column=c_idx)
                    cell.value = val
                    cell.border = border

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()
