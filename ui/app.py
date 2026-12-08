"""
Aplicação principal - LLM Benchmarking Pro

Entrada principal refatorada para usar componentes modulares e executar o benchmarking.
"""

import asyncio
import io
import os
import sys
import time
import warnings
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
os.environ.pop("DOCLING_ARTIFACTS_PATH", None)

# Adicionar raiz do projeto ao path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st  # noqa: E402

try:
    st.set_page_config(
        page_title="LLM Benchmarking Pro",
        layout="wide",
        page_icon="🚀",
        initial_sidebar_state="expanded",
    )
except st.errors.StreamlitAPIException:
    pass


# Imports do projeto
from src.evaluator import evaluator  # noqa: E402
from src.ingestion import ingestor  # noqa: E402
from src.logger import logger  # noqa: E402
from src.orchestrator import orchestrator  # noqa: E402
from src.renderer import renderer  # noqa: E402
from src.utils.env_manager import env_manager  # noqa: E402
from src.validator import validator  # noqa: E402
from ui.components.sidebar import render_sidebar  # noqa: E402

# Suppress warnings
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["LITELLM_LOG"] = "ERROR"
warnings.filterwarnings("ignore")

# Logger da app principal
log = logger.getChild("app")

# Carregar variáveis de ambiente
env_manager.load()


def parse_markdown_table(markdown_text: str) -> pd.DataFrame:
    """Converte uma tabela em Markdown para um DataFrame do Pandas."""
    if not markdown_text or not isinstance(markdown_text, str):
        return pd.DataFrame()

    lines = [line.strip() for line in markdown_text.strip().split("\n")]
    table_lines = []
    for line in lines:
        if line.startswith("|") and line.endswith("|"):
            table_lines.append(line)

    if len(table_lines) < 3:  # Precisa ter no mínimo cabeçalho, separador e 1 linha de dados
        return pd.DataFrame()

    def split_row(row_str):
        cells = row_str.split("|")[1:-1]
        return [cell.strip() for cell in cells]

    headers = split_row(table_lines[0])

    # Ignora separador (índice 1) e processa linhas de dados
    rows = []
    for line in table_lines[2:]:
        row_cells = split_row(line)
        if len(row_cells) < len(headers):
            row_cells += [""] * (len(headers) - len(row_cells))
        else:
            row_cells = row_cells[: len(headers)]
        rows.append(row_cells)

    return pd.DataFrame(rows, columns=headers)


def escape_latex(text: str) -> str:
    """Escapa caracteres especiais do LaTeX para evitar erros de compilação."""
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
    for char in sorted(replacements.keys(), key=len, reverse=True):
        text = text.replace(char, replacements[char])
    return text


def gerar_latex_responses(df):
    latex_content = r"""
\documentclass{article}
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
        resultado = row["Resultado"]

        latex_content += f"\\section{{{idx}. {escape_latex(modelo)}}}\n\n"

        latex_content += r"""
\subsection*{Métricas de Performance}
\begin{itemize}
"""
        latex_content += (
            "    \\item \\textbf{Similaridade Levenshtein:} "
            f"{row.get('Levenshtein Sim (%)', 'N/A')}\\%\n"
        )
        latex_content += (
            f"    \\item \\textbf{{Similaridade Cosseno:}} {row.get('Cosseno Sim', 'N/A')}\n"
        )
        latex_content += (
            f"    \\item \\textbf{{Custo (USD):}} \\${row.get('Custo (USD)', 'N/A'):.6f}\n"
        )
        latex_content += f"    \\item \\textbf{{Latência (s):}} {row.get('Latência (s)', 'N/A')}s\n"
        latex_content += f"    \\item \\textbf{{LaTeX Válido:}} {row.get('LaTeX Válido', 'N/A')}\n"
        latex_content += r"""\end{itemize}

\subsection*{Dados Extraídos da ATA}
"""

        table_df = parse_markdown_table(resultado)
        if not table_df.empty:
            latex_content += (
                r"\begin{longtable}{|p{1.8cm}|p{2cm}|p{1.8cm}|p{1.8cm}|c|p{3.2cm}|p{4.5cm}|}"
                "\n\\hline\n"
                r"\textbf{Data} & \textbf{Tipo} & \textbf{Regime} & \textbf{Ordem} & "
                r"\textbf{Nº} & \textbf{Ponto de Pauta} & \textbf{Descrição do Ponto} \\ \hline"
                "\n\\endhead\n"
            )
            for _, r_data in table_df.iterrows():
                row_vals = []
                for val in r_data.values:
                    row_vals.append(escape_latex(val))
                while len(row_vals) < 7:
                    row_vals.append("")
                row_vals = row_vals[:7]

                latex_content += " & ".join(row_vals) + " \\\\ \\hline\n"

            latex_content += r"\end{longtable}"
            latex_content += "\n\n"
        else:
            latex_content += r"""\begin{lstlisting}[language=Python]
"""
            latex_content += resultado
            latex_content += r"""
\end{lstlisting}
"""

        latex_content += "\\newpage\n"

    latex_content += r"""
\end{document}
"""
    return latex_content


def gerar_excel_responses(df):
    wb = Workbook()

    # 1. Planilha de Resumo
    ws_resumo = wb.active
    ws_resumo.title = "Resumo Geral"

    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    resumo_headers = [
        "Modelo",
        "Similaridade Levenshtein (%)",
        "Similaridade Cosseno",
        "Custo (USD)",
        "Latência (s)",
        "LaTeX Válido",
    ]

    for col_idx, header in enumerate(resumo_headers, 1):
        cell = ws_resumo.cell(row=1, column=col_idx)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for row_idx, (_, row) in enumerate(df.iterrows(), 2):
        ws_resumo.cell(row=row_idx, column=1).value = row["Modelo"]
        ws_resumo.cell(row=row_idx, column=2).value = row.get("Levenshtein Sim (%)", "N/A")
        ws_resumo.cell(row=row_idx, column=3).value = row.get("Cosseno Sim", "N/A")
        ws_resumo.cell(row=row_idx, column=4).value = row.get("Custo (USD)", "N/A")
        ws_resumo.cell(row=row_idx, column=5).value = row.get("Latência (s)", "N/A")
        ws_resumo.cell(row=row_idx, column=6).value = row.get("LaTeX Válido", "N/A")

        for col in range(1, 7):
            cell = ws_resumo.cell(row=row_idx, column=col)
            cell.border = border
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)

    ws_resumo.column_dimensions["A"].width = 30
    for col in ["B", "C", "D", "E", "F"]:
        ws_resumo.column_dimensions[col].width = 20

    # 2. Planilhas Individuais
    data_header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")

    for _, row in df.iterrows():
        modelo_name = row["Modelo"]
        resultado = row["Resultado"]

        table_df = parse_markdown_table(resultado)
        if not table_df.empty:
            sheet_title = modelo_name.split("/")[-1][:30]
            ws_modelo = wb.create_sheet(title=sheet_title)

            col_headers = [
                "Data da reunião",
                "Tipo da reunião",
                "Ordinária/Extraordinária",
                "Ordem da reunião",
                "Número do ponto de pauta",
                "Ponto de pauta",
                "Descrição completa do ponto de pauta",
            ]

            for col_idx, header in enumerate(col_headers, 1):
                cell = ws_modelo.cell(row=1, column=col_idx)
                cell.value = header
                cell.fill = data_header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                cell.border = border

            for row_idx, (_, r_data) in enumerate(table_df.iterrows(), 2):
                row_vals = list(r_data.values)
                if len(row_vals) < 7:
                    row_vals += [""] * (7 - len(row_vals))
                else:
                    row_vals = row_vals[:7]

                for col_idx, val in enumerate(row_vals, 1):
                    cell = ws_modelo.cell(row=row_idx, column=col_idx)
                    cell.value = val
                    cell.border = border
                    if col_idx in [1, 5]:
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                    else:
                        cell.alignment = Alignment(
                            horizontal="left", vertical="top", wrap_text=True
                        )

            ws_modelo.column_dimensions["A"].width = 15
            ws_modelo.column_dimensions["B"].width = 25
            ws_modelo.column_dimensions["C"].width = 25
            ws_modelo.column_dimensions["D"].width = 20
            ws_modelo.column_dimensions["E"].width = 15
            ws_modelo.column_dimensions["F"].width = 40
            ws_modelo.column_dimensions["G"].width = 65

            ws_modelo.row_dimensions[1].height = 25
            for r in range(2, len(table_df) + 2):
                ws_modelo.row_dimensions[r].height = 40

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()


@st.fragment
def render_csv_json_download(df):
    col_csv, col_json = st.columns(2)
    with col_csv:
        st.download_button(
            "Exportar CSV",
            df.to_csv(index=False),
            "benchmark_resultados.csv",
            "text/csv",
            use_container_width=False,
        )
    with col_json:
        st.download_button(
            "Exportar JSON",
            df.to_json(orient="records", indent=2),
            "benchmark_resultados.json",
            "application/json",
            use_container_width=False,
        )


@st.fragment
def render_latex_excel_download(df_ok):
    col_latex, col_excel = st.columns(2)
    with col_latex:
        latex_content = gerar_latex_responses(df_ok)
        st.download_button(
            label="📄 Exportar LaTeX",
            data=latex_content,
            file_name="respostas_llms.tex",
            mime="text/plain",
        )
    with col_excel:
        excel_data = gerar_excel_responses(df_ok)
        st.download_button(
            label="📊 Exportar Excel",
            data=excel_data,
            file_name="respostas_llms.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


TARGET_COLUMNS = [
    "Número do ponto de pauta",
    "Ponto de pauta",
    "Descrição completa do ponto de pauta",
]


def normalize_col_name(col: str) -> str:
    """Normaliza nomes de colunas para matching flexível."""
    import unicodedata

    text = unicodedata.normalize("NFKD", col)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.strip().lower()


def find_target_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Filtra e renomeia colunas do DataFrame para as 3 colunas-alvo.

    Usa matching em duas passadas para evitar ambiguidade:
    1. Match exato (normalizado) — prioridade máxima
    2. Match por substring do mais específico ao menos específico,
       rastreando colunas já usadas para evitar duplicação.
    """
    norm_map = {normalize_col_name(c): c for c in df.columns}

    # Ordenados do mais específico (mais longo) ao menos específico
    # para que "descricao completa do ponto de pauta" seja mapeado antes de "ponto de pauta"
    target_norm_specific_first = [
        ("descricao completa do ponto de pauta", TARGET_COLUMNS[2]),
        ("numero do ponto de pauta", TARGET_COLUMNS[0]),
        ("ponto de pauta", TARGET_COLUMNS[1]),
    ]

    matched = {}
    used_cols = set()

    # Passada 1: match exato (normalizado)
    for norm_key, display_name in target_norm_specific_first:
        for col_norm, col_orig in norm_map.items():
            if col_norm == norm_key and col_orig not in used_cols:
                matched[display_name] = col_orig
                used_cols.add(col_orig)
                break

    # Passada 2: match por substring (do mais específico ao menos)
    for norm_key, display_name in target_norm_specific_first:
        if display_name in matched:
            continue
        for col_norm, col_orig in norm_map.items():
            if col_orig in used_cols:
                continue
            if norm_key in col_norm or col_norm in norm_key:
                matched[display_name] = col_orig
                used_cols.add(col_orig)
                break

    if len(matched) < 3:
        # Fallback: se tem >= 7 colunas, pegar as posições 5, 6, 7 (índices 4, 5, 6)
        if len(df.columns) >= 7:
            selected = df.iloc[:, [4, 5, 6]].copy()
            selected.columns = TARGET_COLUMNS
            return selected
        elif len(df.columns) >= 3:
            selected = df.iloc[:, -3:].copy()
            selected.columns = TARGET_COLUMNS
            return selected
        return pd.DataFrame(columns=TARGET_COLUMNS)

    result = pd.DataFrame()
    for display_name in TARGET_COLUMNS:
        result[display_name] = df[matched[display_name]]
    return result


@st.fragment
def render_comparar_respostas(df_ok):
    """Renderiza a seção de comparação de respostas lado a lado."""

    if "show_comparacao" not in st.session_state:
        st.session_state.show_comparacao = False

    if st.button("🔍 Comparar Respostas", key="btn_comparar_respostas"):
        st.session_state.show_comparacao = not st.session_state.show_comparacao

    if not st.session_state.show_comparacao:
        return

    st.markdown("---")
    st.markdown(
        '<h3 style="color: #00d4ff;">📊 Comparação de Respostas</h3>', unsafe_allow_html=True
    )
    st.caption("Compare as tabelas geradas pelos modelos com a sua planilha de referência.")

    # Upload da planilha do usuário
    uploaded_file = st.file_uploader(
        "📄 Upload da Planilha de Referência (Excel ou CSV)",
        type=["xlsx", "xls", "csv"],
        key="compare_upload_file",
        help=(
            "Envie sua planilha com as colunas: Número do ponto de pauta, "
            "Ponto de pauta, Descrição completa do ponto de pauta"
        ),
    )

    # Processar planilha do usuário
    user_df = pd.DataFrame()
    if uploaded_file:
        try:
            if uploaded_file.name.endswith(".csv"):
                user_df = pd.read_csv(uploaded_file)
            else:
                xls = pd.ExcelFile(uploaded_file)
                # Se houver múltiplas abas, usar a primeira que tenha dados
                for sheet_name in xls.sheet_names:
                    temp = pd.read_excel(xls, sheet_name=sheet_name)
                    if not temp.empty and len(temp.columns) >= 3:
                        user_df = temp
                        break
                if user_df.empty and len(xls.sheet_names) > 0:
                    user_df = pd.read_excel(xls, sheet_name=xls.sheet_names[0])
        except Exception as e:
            st.error(f"Erro ao ler arquivo: {e}")
            return

    if user_df.empty and uploaded_file:
        st.warning("Não foi possível ler dados da planilha enviada.")
        return

    # Filtrar as 3 colunas-alvo da planilha do usuário
    if not user_df.empty:
        user_filtered = find_target_columns(user_df)
    else:
        user_filtered = pd.DataFrame(columns=TARGET_COLUMNS)

    # Gerar tabelas filtradas dos modelos
    model_tables = {}
    for _, row in df_ok.iterrows():
        modelo = row["Modelo"]
        resultado = row.get("Resultado", "")
        table_df = parse_markdown_table(resultado)
        if not table_df.empty:
            filtered = find_target_columns(table_df)
            if not filtered.empty:
                model_tables[modelo] = filtered

    if not model_tables:
        st.warning("Nenhum modelo gerou dados tabulares para comparação.")
        return

    # Estilo CSS para a comparação
    st.markdown(
        """
    <style>
    .compare-header {
        background: linear-gradient(135deg, #00d4ff22, #0072ff22);
        border: 1px solid #00d4ff44;
        border-radius: 12px;
        padding: 10px 16px;
        margin-bottom: 8px;
        text-align: center;
    }
    .compare-header h4 {
        color: #00d4ff;
        margin: 0;
        font-size: 1rem;
    }
    .compare-header p {
        color: #888;
        margin: 0;
        font-size: 0.75rem;
    }
    .user-header {
        background: linear-gradient(135deg, #10b98122, #10b98108);
        border: 1px solid #10b98144;
        border-radius: 12px;
        padding: 10px 16px;
        margin-bottom: 8px;
        text-align: center;
    }
    .user-header h4 {
        color: #10b981;
        margin: 0;
        font-size: 1rem;
    }
    .user-header p {
        color: #888;
        margin: 0;
        font-size: 0.75rem;
    }
    </style>
    """,
        unsafe_allow_html=True,
    )

    # Seletor de modelo para comparação
    model_names = list(model_tables.keys())
    selected_model = st.selectbox(
        "Selecione o modelo para comparar",
        model_names,
        key="compare_model_select",
        format_func=lambda x: x.split("/")[-1],
    )

    st.markdown("")

    # Layout lado a lado
    col_model, col_user = st.columns(2)

    with col_model:
        model_short = selected_model.split("/")[-1] if selected_model else ""
        st.markdown(
            f'<div class="compare-header"><h4>🤖 {model_short}</h4>'
            f"<p>Gerado pelo modelo</p></div>",
            unsafe_allow_html=True,
        )
        if selected_model and selected_model in model_tables:
            model_data = model_tables[selected_model]
            st.dataframe(
                model_data,
                use_container_width=True,
                height=min(400, 45 + len(model_data) * 35),
                hide_index=True,
            )
            st.caption(f"{len(model_data)} linhas")
        else:
            st.info("Nenhum dado tabular disponível para este modelo.")

    with col_user:
        st.markdown(
            '<div class="user-header"><h4>📋 Planilha do Usuário</h4>'
            "<p>Referência enviada</p></div>",
            unsafe_allow_html=True,
        )
        if not user_filtered.empty:
            st.dataframe(
                user_filtered,
                use_container_width=True,
                height=min(400, 45 + len(user_filtered) * 35),
                hide_index=True,
            )
            st.caption(f"{len(user_filtered)} linhas")
        elif uploaded_file:
            st.warning("As colunas-alvo não foram encontradas na planilha.")
        else:
            st.info("⬆️ Faça upload de uma planilha de referência acima.")

    # Resumo da comparação (se ambos disponíveis)
    if not user_filtered.empty and selected_model in model_tables:
        model_data = model_tables[selected_model]
        st.markdown("---")
        c1, c2, c3 = st.columns(3)
        c1.metric("Linhas (Modelo)", len(model_data))
        c2.metric("Linhas (Usuário)", len(user_filtered))
        diff = len(model_data) - len(user_filtered)
        c3.metric("Diferença", f"{diff:+d} linhas")


# CSS customizado
def inject_custom_css(dark_mode: bool = True):
    """Injeta CSS customizado para tema"""
    if dark_mode:
        theme_color = "#00d4ff"
        bg = "#0e1117"
        text = "#e0e0e0"
    else:
        theme_color = "#0072ff"
        bg = "#f0f2f6"
        text = "#1a1a2e"

    st.markdown(
        f"""
    <style>
    .stApp {{ background-color: {bg}; color: {text}; }}
    .stButton>button {{
        background: linear-gradient(135deg, {theme_color}, #0072ff);
        color: white; border-radius: 12px; border: none;
        font-weight: 700; transition: all 0.3s ease;
    }}
    .stButton>button:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(0, 212, 255, 0.4);
    }}
    </style>
    """,
        unsafe_allow_html=True,
    )


# Setup da aplicação
inject_custom_css(st.session_state.get("dark_mode", True))

# Renderizar sidebar
render_sidebar()

# Se o benchmark foi iniciado
if st.session_state.get("start_benchmark", False):
    st.markdown("# 🚀 Executando Benchmarking")
    st.markdown("### Acompanhe o progresso e os resultados abaixo")

    if st.button("⬅️ Voltar para a Página Inicial"):
        st.session_state.start_benchmark = False
        if "benchmark_results" in st.session_state:
            del st.session_state["benchmark_results"]
        st.rerun()

    st.divider()

    # Se já temos resultados salvos na sessão, usamos para evitar re-execução em interações
    if "benchmark_results" in st.session_state:
        results = st.session_state.benchmark_results
    else:
        benchmark_data = st.session_state.get("benchmark_data", {})
        uploaded_pdf = benchmark_data.get("pdf")
        gabarito_text = benchmark_data.get("gabarito")
        selected_models = benchmark_data.get("models")

        if not uploaded_pdf or not gabarito_text or not selected_models:
            st.error("Dados do benchmark incompletos. Por favor, preencha os campos na sidebar.")
            results = []
        else:
            # Criar diretório temporário se não existir
            os.makedirs("temp", exist_ok=True)
            temp_path = os.path.join("temp", uploaded_pdf.name)
            with open(temp_path, "wb") as f:
                f.write(uploaded_pdf.getbuffer())

            results = []
            progress = st.progress(0, text="Iniciando pipeline...")

            async def run_benchmark():
                with st.status("Pipeline de Benchmarking em Execução...", expanded=True) as status:
                    st.write("Passo 1/3: Extraindo texto do PDF...")
                    try:
                        text_ata = ingestor.extract_text(temp_path)
                        st.write(f"Texto extraído: {len(text_ata)} caracteres")
                    except Exception as e:
                        st.error(f"Erro ao extrair texto do PDF: {e}")
                        status.update(label="Falha na extração de texto", state="error")
                        return

                    total = len(selected_models)
                    for i, model in enumerate(selected_models):
                        st.write(f"Passo 2/3: Processando {model}...")
                        start_t = time.time()

                        try:
                            response = await orchestrator.processar_ata(text_ata, model)
                        except Exception as e:
                            response = {"status": "error", "error": str(e)}

                        elapsed = time.time() - start_t

                        if response.get("status") == "success":
                            content = response.get("content", "")
                            extracted = content

                            st.write(f"Passo 3/3: Calculando métricas para {model}...")
                            metrics = evaluator.run_suite(extracted, gabarito_text)

                            ctx = {
                                "titulo": "TCC Benchmarking",
                                "data": "2026",
                                "participantes": ["LLM"],
                                "decisoes": extracted,
                            }
                            tex = renderer.render("ata_template.tex", ctx)
                            val = validator.check_integrity(tex)

                            results.append(
                                {
                                    "Modelo": model,
                                    "Provedor": model.split("/")[0].upper(),
                                    "Levenshtein Sim (%)": round(
                                        metrics.get("levenshtein_sim", 0), 2
                                    ),
                                    "Cosseno Sim": round(metrics.get("cosine_sim", 0), 3),
                                    "Custo (USD)": round(response.get("cost", 0.0), 6),
                                    "Latência (s)": round(elapsed, 2),
                                    "LaTeX Válido": (
                                        "Sim" if val.get("status") == "Success" else "Não"
                                    ),
                                    "Idêntico": (
                                        "Sim" if metrics.get("is_identical", False) else "Não"
                                    ),
                                    "Resultado": content,
                                    "Status": "Sucesso",
                                }
                            )
                        else:
                            error_msg = response.get("error", "Erro desconhecido")

                            # Tratamento amigável para indisponibilidade, rate limit ou timeout
                            if any(
                                term in error_msg.lower()
                                for term in [
                                    "503",
                                    "serviceunavailableerror",
                                    "high demand",
                                    "overloaded",
                                    "temporary",
                                ]
                            ):
                                friendly_msg = (
                                    "Serviço temporariamente indisponível "
                                    "(limites/alta demanda). Tente novamente em alguns segundos."
                                )
                            elif any(
                                term in error_msg.lower()
                                for term in ["429", "ratelimit", "too many requests"]
                            ):
                                friendly_msg = (
                                    "Limite de requisições atingido. "
                                    "Tente novamente em alguns segundos."
                                )
                            elif "timeout" in error_msg.lower():
                                friendly_msg = (
                                    "Tempo limite excedido. A API demorou muito para responder."
                                )
                            else:
                                friendly_msg = error_msg[:200]

                            st.error(f"Falha em {model}: {friendly_msg}")
                            results.append(
                                {
                                    "Modelo": model,
                                    "Provedor": model.split("/")[0].upper(),
                                    "Levenshtein Sim (%)": 0,
                                    "Cosseno Sim": 0,
                                    "Custo (USD)": 0,
                                    "Latência (s)": round(elapsed, 2),
                                    "LaTeX Válido": "N/A",
                                    "Idêntico": "N/A",
                                    "Resultado": f"Falha na execução: {friendly_msg}",
                                    "Status": "Falha",
                                }
                            )

                        progress.progress((i + 1) / total, text=f"Processado {i+1}/{total} modelos")

                    status.update(label="Pipeline Concluído!", state="complete")

            asyncio.run(run_benchmark())

            # Salva resultados no estado da sessão para evitar re-execução em downloads/interações
            if results:
                st.session_state.benchmark_results = results

        if results:
            df = pd.DataFrame(results)
            df_ok = df[df["Status"] == "Sucesso"]
            df_fail = df[df["Status"] == "Falha"]

            st.markdown("---")
            st.markdown(
                '<h2 style="color: #00d4ff;">Resultados do Benchmarking</h2>',
                unsafe_allow_html=True,
            )

            if not df_ok.empty:
                best_idx = df_ok["Levenshtein Sim (%)"].idxmax()
                best_model = df_ok.loc[best_idx, "Modelo"]
                best_lev = df_ok.loc[best_idx, "Levenshtein Sim (%)"]
                best_cos = df_ok.loc[best_idx, "Cosseno Sim"]
                cheapest_idx = df_ok["Custo (USD)"].idxmin()
                cheapest = df_ok.loc[cheapest_idx, "Modelo"]
                fastest_idx = df_ok["Latência (s)"].idxmin()
                fastest = df_ok.loc[fastest_idx, "Modelo"]

                r1, r2, r3, r4 = st.columns(4)
                r1.metric("Modelos Testados", f"{len(df_ok)}/{len(df)}")
                r2.metric("Melhor Precisão", f"{best_lev}%", best_model.split("/")[-1])
                r3.metric(
                    "Mais Barato",
                    f"${df_ok.loc[cheapest_idx, 'Custo (USD)']:.6f}",
                    cheapest.split("/")[-1],
                )
                r4.metric(
                    "Mais Rápido",
                    f"{df_ok.loc[fastest_idx, 'Latência (s)']}s",
                    fastest.split("/")[-1],
                )

            st.markdown("---")

            tab_cards, tab_charts, tab_radar, tab_table, tab_llm_outputs, tab_detail = st.tabs(
                ["Cards", "Gráficos", "Radar", "Tabela", "Respostas das LLMs", "Análise Detalhada"]
            )

            dark_mode = st.session_state.get("dark_mode", True)

            with tab_cards:
                if not df_ok.empty:
                    cols = st.columns(len(df_ok))
                    colors = ["#00d4ff", "#7c3aed", "#10b981", "#f59e0b", "#ef4444"]
                    for i, (_, row) in enumerate(df_ok.iterrows()):
                        color = colors[i % len(colors)]
                        with cols[i]:
                            nome = row["Modelo"].split("/")[-1]
                            prov = row["Provedor"]
                            is_best = row["Modelo"] == best_model
                            badge = " &#11088;" if is_best else ""
                            st.markdown(
                                f"""
                            <div style="background: linear-gradient(135deg, {color}22, {color}08);
                                        border: 1px solid {color}44; border-radius: 16px;
                                        padding: 20px; text-align: center;">
                                <h3 style="color: {color}; margin: 0;">{nome}{badge}</h3>
                                <p style="color: #888; font-size: 0.8rem;">{prov}</p>
                                <h1 style="color: {color}; margin: 8px 0;">
                                    {row['Levenshtein Sim (%)']}%
                                </h1>
                                <p style="font-size: 0.85rem;">Levenshtein</p>
                                <hr style="border-color: {color}33;">
                                <p>Cosseno: <strong>{row['Cosseno Sim']}</strong></p>
                                <p>Custo: <strong>${row['Custo (USD)']:.6f}</strong></p>
                                <p>Latência: <strong>{row['Latência (s)']}s</strong></p>
                                <p>LaTeX: <strong>{row['LaTeX Válido']}</strong></p>
                            </div>
                            """,
                                unsafe_allow_html=True,
                            )

                if not df_fail.empty:
                    st.markdown("#### Modelos com Falha")
                    for _, row in df_fail.iterrows():
                        st.error(f"{row['Modelo']} - Latência: {row['Latência (s)']}s")

            with tab_charts:
                if not df_ok.empty:
                    c1, c2 = st.columns(2)
                    tmpl = "plotly_dark" if dark_mode else "plotly_white"
                    palette = ["#00d4ff", "#7c3aed", "#10b981", "#f59e0b"]

                    with c1:
                        st.subheader("Similaridade Levenshtein")
                        fig1 = px.bar(
                            df_ok,
                            x="Modelo",
                            y="Levenshtein Sim (%)",
                            color="Provedor",
                            template=tmpl,
                            color_discrete_sequence=palette,
                            text="Levenshtein Sim (%)",
                        )
                        fig1.update_traces(textposition="outside", texttemplate="%{text}%")
                        fig1.update_layout(
                            plot_bgcolor="rgba(0,0,0,0)",
                            paper_bgcolor="rgba(0,0,0,0)",
                            yaxis_range=[0, 105],
                            showlegend=False,
                        )
                        st.plotly_chart(fig1, use_container_width=True)

                    with c2:
                        st.subheader("Similaridade de Cosseno")
                        fig_cos = px.bar(
                            df_ok,
                            x="Modelo",
                            y="Cosseno Sim",
                            color="Provedor",
                            template=tmpl,
                            color_discrete_sequence=palette,
                            text="Cosseno Sim",
                        )
                        fig_cos.update_traces(textposition="outside", texttemplate="%{text:.3f}")
                        fig_cos.update_layout(
                            plot_bgcolor="rgba(0,0,0,0)",
                            paper_bgcolor="rgba(0,0,0,0)",
                            yaxis_range=[0, 1.1],
                            showlegend=False,
                        )
                        st.plotly_chart(fig_cos, use_container_width=True)

                    c3, c4 = st.columns(2)
                    with c3:
                        st.subheader("Custo por Modelo (USD)")
                        fig_cost = px.bar(
                            df_ok,
                            x="Modelo",
                            y="Custo (USD)",
                            color="Provedor",
                            template=tmpl,
                            color_discrete_sequence=palette,
                            text="Custo (USD)",
                        )
                        fig_cost.update_traces(textposition="outside", texttemplate="$%{text:.6f}")
                        fig_cost.update_layout(
                            plot_bgcolor="rgba(0,0,0,0)",
                            paper_bgcolor="rgba(0,0,0,0)",
                            showlegend=False,
                        )
                        st.plotly_chart(fig_cost, use_container_width=True)

                    with c4:
                        st.subheader("Latência (segundos)")
                        fig_lat = px.bar(
                            df_ok,
                            x="Modelo",
                            y="Latência (s)",
                            color="Provedor",
                            template=tmpl,
                            color_discrete_sequence=palette,
                            text="Latência (s)",
                        )
                        fig_lat.update_traces(textposition="outside", texttemplate="%{text}s")
                        fig_lat.update_layout(
                            plot_bgcolor="rgba(0,0,0,0)",
                            paper_bgcolor="rgba(0,0,0,0)",
                            showlegend=False,
                        )
                        st.plotly_chart(fig_lat, use_container_width=True)

                    # Scatter Custo vs Qualidade
                    st.subheader("Custo-Benefício (Custo vs Precisão)")
                    fig2 = px.scatter(
                        df_ok,
                        x="Custo (USD)",
                        y="Levenshtein Sim (%)",
                        size="Latência (s)",
                        color="Modelo",
                        text="Modelo",
                        template=tmpl,
                        color_discrete_sequence=palette,
                        size_max=50,
                    )
                    fig2.update_traces(textposition="top center")
                    fig2.update_layout(
                        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", height=500
                    )
                    st.plotly_chart(fig2, use_container_width=True)

            with tab_radar:
                if not df_ok.empty and len(df_ok) > 1:
                    st.subheader("Comparação Multidimensional")
                    fig3 = go.Figure()
                    max_lat = df_ok["Latência (s)"].max() if df_ok["Latência (s)"].max() > 0 else 1
                    max_cost = df_ok["Custo (USD)"].max() if df_ok["Custo (USD)"].max() > 0 else 1

                    for idx, (_, row) in enumerate(df_ok.iterrows()):
                        vel = (1 - row["Latência (s)"] / max_lat) * 100 if max_lat > 0 else 50
                        eco = (1 - row["Custo (USD)"] / max_cost) * 100 if max_cost > 0 else 50
                        latex_s = 100 if row["LaTeX Válido"] == "Sim" else 0

                        fig3.add_trace(
                            go.Scatterpolar(
                                r=[
                                    row["Levenshtein Sim (%)"],
                                    row["Cosseno Sim"] * 100,
                                    vel,
                                    eco,
                                    latex_s,
                                ],
                                theta=["Levenshtein", "Cosseno", "Velocidade", "Economia", "LaTeX"],
                                fill="toself",
                                name=row["Modelo"].split("/")[-1],
                                line=dict(color=palette[idx % len(palette)]),
                            )
                        )

                    fig3.update_layout(
                        polar=dict(
                            bgcolor="rgba(0,0,0,0)",
                            radialaxis=dict(range=[0, 100], showticklabels=True),
                        ),
                        plot_bgcolor="rgba(0,0,0,0)",
                        paper_bgcolor="rgba(0,0,0,0)",
                        template=tmpl,
                        height=550,
                        legend=dict(
                            orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5
                        ),
                    )
                    st.plotly_chart(fig3, use_container_width=True)

                    st.subheader("Score Individual")
                    gauge_cols = st.columns(len(df_ok))
                    for i, (_, row) in enumerate(df_ok.iterrows()):
                        with gauge_cols[i]:
                            score = row["Levenshtein Sim (%)"]
                            fig_g = go.Figure(
                                go.Indicator(
                                    mode="gauge+number",
                                    value=score,
                                    title={
                                        "text": row["Modelo"].split("/")[-1],
                                        "font": {"size": 14},
                                    },
                                    gauge={
                                        "axis": {"range": [0, 100]},
                                        "bar": {"color": palette[i % len(palette)]},
                                        "bgcolor": "rgba(0,0,0,0)",
                                        "steps": [
                                            {"range": [0, 40], "color": "rgba(239, 68, 68, 0.2)"},
                                            {"range": [40, 70], "color": "rgba(245, 158, 11, 0.2)"},
                                            {
                                                "range": [70, 100],
                                                "color": "rgba(16, 185, 129, 0.2)",
                                            },
                                        ],
                                    },
                                    number={"suffix": "%"},
                                )
                            )
                            fig_g.update_layout(
                                height=250,
                                paper_bgcolor="rgba(0,0,0,0)",
                                font={"color": "#e0e0e0" if dark_mode else "#1a1a2e"},
                            )
                            st.plotly_chart(fig_g, use_container_width=True)
                elif not df_ok.empty:
                    st.info("Selecione 2 ou mais modelos para ver o gráfico radar.")

            with tab_table:
                st.subheader("Resultados Completos")
                st.dataframe(df, use_container_width=True, height=400)

                render_csv_json_download(df)

            with tab_llm_outputs:
                st.subheader("Conteúdo Gerado pelos Modelos")
                if not df_ok.empty:
                    col_downloads, col_compare = st.columns([2, 1])
                    with col_downloads:
                        render_latex_excel_download(df_ok)
                    with col_compare:
                        pass  # espaço reservado para alinhamento

                    # Seção de comparação
                    render_comparar_respostas(df_ok)

                    st.markdown("---")

                    for _, row in df_ok.iterrows():
                        with st.expander(f"Resultado: {row['Modelo']}", expanded=True):
                            st.markdown(row["Resultado"])
                else:
                    st.info("Nenhum resultado com sucesso para exibir.")

            with tab_detail:
                if not df_ok.empty:
                    st.subheader("Ranking Final")
                    ranking = df_ok.sort_values("Levenshtein Sim (%)", ascending=False).reset_index(
                        drop=True
                    )
                    ranking.index += 1
                    ranking.index.name = "Posição"
                    st.dataframe(
                        ranking[
                            [
                                "Modelo",
                                "Levenshtein Sim (%)",
                                "Cosseno Sim",
                                "Custo (USD)",
                                "Latência (s)",
                                "LaTeX Válido",
                            ]
                        ],
                        use_container_width=True,
                    )

                    st.subheader("Conclusão Automática")
                    best_r = ranking.iloc[0]
                    st.success(
                        f"O modelo **{best_r['Modelo']}** obteve a melhor performance com "
                        f"**{best_r['Levenshtein Sim (%)']}%** de similaridade Levenshtein e "
                        f"**{best_r['Cosseno Sim']}** de similaridade de cosseno, "
                        f"com custo de **${best_r['Custo (USD)']:.6f}** e "
                        f"latência de **{best_r['Latência (s)']}s**."
                    )

                    if len(ranking) > 1:
                        worst_r = ranking.iloc[-1]
                        diff_lev = best_r["Levenshtein Sim (%)"] - worst_r["Levenshtein Sim (%)"]
                        st.info(
                            "Diferença entre melhor e pior modelo: "
                            f"**{diff_lev:.2f}pp** em Levenshtein. "
                            f"O modelo mais econômico foi **{df_ok.loc[cheapest_idx, 'Modelo']}** "
                            f"e o mais rápido foi **{df_ok.loc[fastest_idx, 'Modelo']}**."
                        )

else:
    # Conteúdo principal (Home)
    st.markdown("# 🚀 LLM Benchmarking Pro")
    st.markdown("### Sistema de Benchmarking para Extração de ATAs com LLMs")

    st.divider()

    # Dashboard inicial
    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Estado", "✅ Pronto")

    with col2:
        apis_ok = env_manager.get_configured_count()
        st.metric("APIs Configuradas", f"{apis_ok}/4")

    with col3:
        st.metric("Versão", "1.0.0")

    st.divider()

    # Info sobre projeto
    st.markdown(
        """
    ## 📊 O que é Benchmarking?

    Benchmarking é o processo de avaliar e comparar o desempenho de diferentes modelos
    em uma tarefa específica. Neste caso, estamos comparando modelos de IA (LLMs)
    na **extração de informações de ATAs** (Atas de Reunião).

    ### Métricas Avaliadas

    - **Levenshtein**: Mede a distância mínima de edições entre textos (0-100%)
    - **Cosseno**: Compara similaridade semântica entre vetores (0-1)
    - **Custo**: Preço cobrado pela API (USD)
    - **Latência**: Tempo de resposta do modelo (segundos)
    - **LaTeX**: Validação sintática do documento gerado

    ---

    ## 🎯 Como Usar

    1. **Configure suas API Keys** na barra lateral (grátis no Google e Groq)
    2. **Selecione os modelos** que deseja comparar
    3. **Faça upload da ATA** (PDF) e cole o **gabarito** (texto esperado)
    4. **Clique em "Iniciar Benchmarking"** e aguarde os resultados
    5. **Analise gráficos e dados** de performance de cada modelo
    6. **Exporte resultados** em CSV, JSON, Excel ou LaTeX

    ---

    ## 📚 Documentação

    - [GitHub](https://github.com)
    - [Relatório do Projeto](./RELATORIO_PROJETO.md)
    - [Melhorias Recomendadas](./MELHORIAS_RECOMENDADAS.md)

    ---

    **Desenvolvido com ❤️ para TCC | v1.0.0**
    """,
        unsafe_allow_html=True,
    )

log.info("App loaded successfully")
