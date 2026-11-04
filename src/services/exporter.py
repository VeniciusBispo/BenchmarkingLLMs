import io
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

def parse_markdown_table(markdown_text: str) -> pd.DataFrame:
    """Converte uma tabela em Markdown para um DataFrame do Pandas."""
    if not markdown_text or not isinstance(markdown_text, str):
        return pd.DataFrame()
        
    lines = [line.strip() for line in markdown_text.strip().split('\n')]
    table_lines = [line for line in lines if line.startswith('|') and line.endswith('|')]
    
    if len(table_lines) < 3:
        return pd.DataFrame()
        
    def split_row(row_str):
        cells = row_str.split('|')[1:-1]
        return [cell.strip() for cell in cells]
        
    headers = split_row(table_lines[0])
    rows = []
    for line in table_lines[2:]:
        row_cells = split_row(line)
        if len(row_cells) < len(headers):
            row_cells += [''] * (len(headers) - len(row_cells))
        else:
            row_cells = row_cells[:len(headers)]
        rows.append(row_cells)
        
    return pd.DataFrame(rows, columns=headers)

def escape_latex(text: str) -> str:
    """Escapa caracteres especiais do LaTeX."""
    if not isinstance(text, str):
        return str(text)
    replacements = {
        '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#',
        '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}',
        '^': r'\textasciicircum{}', '\\': r'\textbackslash{}',
    }
    for char in sorted(replacements.keys(), key=len, reverse=True):
        text = text.replace(char, replacements[char])
    return text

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
        modelo = row['Modelo']
        resultado = row.get('Resultado', '')
        
        latex_content += f"\\section{{{idx}. {escape_latex(modelo)}}}\n\n"
        latex_content += r"""\subsection*{Métricas de Performance}
\begin{itemize}
"""
        latex_content += f"    \\item \\textbf{{Similaridade Levenshtein:}} {row.get('Levenshtein Sim (%)', 'N/A')}\\%\n"
        latex_content += f"    \\item \\textbf{{Similaridade Cosseno:}} {row.get('Cosseno Sim', 'N/A')}\n"
        latex_content += f"    \\item \\textbf{{Custo (USD):}} \\${row.get('Custo (USD)', 0):.6f}\n"
        latex_content += f"    \\item \\textbf{{Latência (s):}} {row.get('Latência (s)', 'N/A')}s\n"
        latex_content += f"    \\item \\textbf{{LaTeX Válido:}} {row.get('LaTeX Válido', 'N/A')}\n"
        latex_content += r"""\end{itemize}

\subsection*{Dados Extraídos da ATA}
"""
        table_df = parse_markdown_table(resultado)
        if not table_df.empty:
            latex_content += r"""\begin{longtable}{|p{1.8cm}|p{2cm}|p{1.8cm}|p{1.8cm}|c|p{3.2cm}|p{4.5cm}|}
\hline
\textbf{Data} & \textbf{Tipo} & \textbf{Regime} & \textbf{Ordem} & \textbf{Nº} & \textbf{Ponto de Pauta} & \textbf{Descrição do Ponto} \\ \hline
\endhead
"""
            for _, r_data in table_df.iterrows():
                row_vals = [escape_latex(val) for val in r_data.values]
                while len(row_vals) < 7:
                    row_vals.append("")
                row_vals = row_vals[:7]
                latex_content += " & ".join(row_vals) + " \\\\ \\hline\n"
            latex_content += r"\end{longtable}" + "\n\n"
        else:
            latex_content += r"""\begin{lstlisting}
""" + resultado + r"""
\end{lstlisting}
"""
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
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )
    
    resumo_headers = ["Modelo", "Similaridade Levenshtein (%)", "Similaridade Cosseno", 
                      "Custo (USD)", "Latência (s)", "LaTeX Válido"]
    
    for col_idx, header in enumerate(resumo_headers, 1):
        cell = ws_resumo.cell(row=1, column=col_idx)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        
    for row_idx, (_, row) in enumerate(df.iterrows(), 2):
        ws_resumo.cell(row=row_idx, column=1).value = row['Modelo']
        ws_resumo.cell(row=row_idx, column=2).value = row.get('Levenshtein Sim (%)', 'N/A')
        ws_resumo.cell(row=row_idx, column=3).value = row.get('Cosseno Sim', 'N/A')
        ws_resumo.cell(row=row_idx, column=4).value = row.get('Custo (USD)', 'N/A')
        ws_resumo.cell(row=row_idx, column=5).value = row.get('Latência (s)', 'N/A')
        ws_resumo.cell(row=row_idx, column=6).value = row.get('LaTeX Válido', 'N/A')
        for col in range(1, 7):
            cell = ws_resumo.cell(row=row_idx, column=col)
            cell.border = border
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            
    ws_resumo.column_dimensions['A'].width = 30
    for col in ['B', 'C', 'D', 'E', 'F']:
        ws_resumo.column_dimensions[col].width = 22

    # Planilhas Individuais com o Markdown parseado
    for _, row in df.iterrows():
        modelo_name = str(row['Modelo']).split('/')[-1][:30]
        resultado = row.get('Resultado', '')
        table_df = parse_markdown_table(resultado)
        if not table_df.empty:
            ws_mod = wb.create_sheet(title=modelo_name)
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

