import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
os.environ.pop("DOCLING_ARTIFACTS_PATH", None)

"""
Aplicação principal - LLM Benchmarking Pro

Entrada principal refatorada para usar componentes modulares e executar o benchmarking.
"""

import sys
import warnings
import time
import asyncio
import io
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

# Adicionar raiz do projeto ao path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import streamlit as st

# Imports do projeto
from src.logger import logger
from src.utils.env_manager import env_manager
from ui.components.sidebar import render_sidebar

# Services/Modules
from src.orchestrator import orchestrator
from src.ingestion import ingestor
from src.evaluator import evaluator
from src.validator import validator
from src.renderer import renderer

# Suppress warnings
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["LITELLM_LOG"] = "ERROR"
warnings.filterwarnings("ignore")

# Logger da app principal
log = logger.getChild("app")

# Carregar variáveis de ambiente
env_manager.load()


def gerar_latex_responses(df):
    latex_content = r"""
\documentclass{article}
\usepackage[utf-8]{inputenc}
\usepackage[portuguese]{babel}
\usepackage{xcolor}
\usepackage{listings}
\usepackage{hyperref}

\lstset{
    breaklines=true,
    basicstyle=\ttfamily\small,
    backgroundcolor=\color{gray!10},
    frame=single,
    rulecolor=\color{black!30},
    numbers=left,
    numberstyle=\tiny,
}

\title{Respostas Geradas - Benchmarking de LLMs}
\author{LLM Benchmarking Pro}
\date{\today}

\begin{document}

\maketitle
\tableofcontents
\newpage

"""
    
    for idx, (_, row) in enumerate(df.iterrows(), 1):
        modelo = row['Modelo']
        resultado = row['Resultado']
        
        latex_content += f"""
\\section{{{idx}. {modelo}}}

\\subsection*{{Métricas}}
\\begin{{itemize}}
    \\item \\textbf{{Similaridade Levenshtein:}} {row.get('Levenshtein Sim (%)', 'N/A')}\\%
    \\item \\textbf{{Similaridade Cosseno:}} {row.get('Cosseno Sim', 'N/A')}
    \\item \\textbf{{Custo (USD):}} \\${row.get('Custo (USD)', 'N/A'):.6f}
    \\item \\textbf{{Latência (s):}} {row.get('Latencia (s)', 'N/A')}s
    \\item \\textbf{{LaTeX Válido:}} {row.get('LaTeX Valido', 'N/A')}
\\end{{itemize}}

\\subsection*{{Resposta Gerada}}
\\begin{{lstlisting}}[language=Python]
{resultado}
\\end{{lstlisting}}

\\vspace{{1cm}}
"""
    
    latex_content += r"""
\end{document}
"""
    return latex_content


def gerar_excel_responses(df):
    wb = Workbook()
    ws = wb.active
    ws.title = "Respostas"
    
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    headers = ["Modelo", "Similaridade Levenshtein (%)", "Similaridade Cosseno", 
               "Custo (USD)", "Latência (s)", "LaTeX Válido", "Resposta"]
    
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.value = header
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    
    for row_idx, (_, row) in enumerate(df.iterrows(), 2):
        ws.cell(row=row_idx, column=1).value = row['Modelo']
        ws.cell(row=row_idx, column=2).value = row.get('Levenshtein Sim (%)', 'N/A')
        ws.cell(row=row_idx, column=3).value = row.get('Cosseno Sim', 'N/A')
        ws.cell(row=row_idx, column=4).value = row.get('Custo (USD)', 'N/A')
        ws.cell(row=row_idx, column=5).value = row.get('Latencia (s)', 'N/A')
        ws.cell(row=row_idx, column=6).value = row.get('LaTeX Valido', 'N/A')
        ws.cell(row=row_idx, column=7).value = row.get('Resultado', 'N/A')
        
        for col in range(1, 8):
            cell = ws.cell(row=row_idx, column=col)
            cell.border = border
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    
    ws.column_dimensions['A'].width = 25
    ws.column_dimensions['B'].width = 20
    ws.column_dimensions['C'].width = 20
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 15
    ws.column_dimensions['F'].width = 15
    ws.column_dimensions['G'].width = 60
    
    ws.row_dimensions[1].height = 30
    for row_idx in range(2, len(df) + 2):
        ws.row_dimensions[row_idx].height = 50
    
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()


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
        st.rerun()
        
    st.divider()
    
    benchmark_data = st.session_state.get("benchmark_data", {})
    uploaded_pdf = benchmark_data.get("pdf")
    gabarito_text = benchmark_data.get("gabarito")
    selected_models = benchmark_data.get("models")
    
    if not uploaded_pdf or not gabarito_text or not selected_models:
        st.error("Dados do benchmark incompletos. Por favor, preencha os campos na sidebar.")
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
                            "decisoes": extracted
                        }
                        tex = renderer.render("ata_template.tex", ctx)
                        val = validator.check_integrity(tex)
                        
                        results.append({
                            "Modelo": model,
                            "Provedor": model.split("/")[0].upper(),
                            "Levenshtein Sim (%)": round(metrics.get("levenshtein_sim", 0), 2),
                            "Cosseno Sim": round(metrics.get("cosine_sim", 0), 3),
                            "Custo (USD)": round(response.get("cost", 0.0), 6),
                            "Latência (s)": round(elapsed, 2),
                            "LaTeX Válido": "Sim" if val.get("status") == "Success" else "Não",
                            "Idêntico": "Sim" if metrics.get("is_identical", False) else "Não",
                            "Resultado": content,
                            "Status": "Sucesso"
                        })
                    else:
                        error_msg = response.get("error", "Erro desconhecido")
                        
                        # Tratamento amigável para erros de indisponibilidade ou rate limit
                        if any(term in error_msg.lower() for term in ["503", "serviceunavailableerror", "high demand", "overloaded", "temporary"]):
                            friendly_msg = "Serviço temporariamente indisponível (limites/alta demanda). Tente novamente em alguns segundos."
                        elif any(term in error_msg.lower() for term in ["429", "ratelimit", "too many requests"]):
                            friendly_msg = "Limite de requisições atingido. Tente novamente em alguns segundos."
                        else:
                            friendly_msg = error_msg[:200]
                            
                        st.error(f"Falha em {model}: {friendly_msg}")
                        results.append({
                            "Modelo": model,
                            "Provedor": model.split("/")[0].upper(),
                            "Levenshtein Sim (%)": 0,
                            "Cosseno Sim": 0,
                            "Custo (USD)": 0,
                            "Latência (s)": round(elapsed, 2),
                            "LaTeX Válido": "N/A",
                            "Idêntico": "N/A",
                            "Resultado": f"Falha na execução: {friendly_msg}",
                            "Status": "Falha"
                        })
                    
                    progress.progress((i + 1) / total, text=f"Processado {i+1}/{total} modelos")
                
                status.update(label="Pipeline Concluído!", state="complete")
        
        asyncio.run(run_benchmark())

        if results:
            df = pd.DataFrame(results)
            df_ok = df[df["Status"] == "Sucesso"]
            df_fail = df[df["Status"] == "Falha"]
            
            st.markdown("---")
            st.markdown('<h2 style="color: #00d4ff;">Resultados do Benchmarking</h2>', unsafe_allow_html=True)
            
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
                r2.metric("Melhor Precisão", f"{best_lev}%", best_model.split('/')[-1])
                r3.metric("Mais Barato", f"${df_ok.loc[cheapest_idx, 'Custo (USD)']:.6f}", cheapest.split('/')[-1])
                r4.metric("Mais Rápido", f"{df_ok.loc[fastest_idx, 'Latência (s)']}s", fastest.split('/')[-1])
            
            st.markdown("---")
            
            tab_cards, tab_charts, tab_radar, tab_table, tab_llm_outputs, tab_detail = st.tabs([
                "Cards", "Gráficos", "Radar", "Tabela", "Respostas das LLMs", "Análise Detalhada"
            ])
            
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
                            is_best = (row["Modelo"] == best_model)
                            badge = " &#11088;" if is_best else ""
                            st.markdown(f"""
                            <div style="background: linear-gradient(135deg, {color}22, {color}08); 
                                        border: 1px solid {color}44; border-radius: 16px; 
                                        padding: 20px; text-align: center;">
                                <h3 style="color: {color}; margin: 0;">{nome}{badge}</h3>
                                <p style="color: #888; font-size: 0.8rem;">{prov}</p>
                                <h1 style="color: {color}; margin: 8px 0;">{row['Levenshtein Sim (%)']}%</h1>
                                <p style="font-size: 0.85rem;">Levenshtein</p>
                                <hr style="border-color: {color}33;">
                                <p>Cosseno: <strong>{row['Cosseno Sim']}</strong></p>
                                <p>Custo: <strong>${row['Custo (USD)']:.6f}</strong></p>
                                <p>Latência: <strong>{row['Latência (s)']}s</strong></p>
                                <p>LaTeX: <strong>{row['LaTeX Válido']}</strong></p>
                            </div>
                            """, unsafe_allow_html=True)
                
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
                        fig1 = px.bar(df_ok, x="Modelo", y="Levenshtein Sim (%)", color="Provedor",
                                      template=tmpl, color_discrete_sequence=palette,
                                      text="Levenshtein Sim (%)")
                        fig1.update_traces(textposition="outside", texttemplate="%{text}%")
                        fig1.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                           yaxis_range=[0, 105], showlegend=False)
                        st.plotly_chart(fig1, use_container_width=True)
                    
                    with c2:
                        st.subheader("Similaridade de Cosseno")
                        fig_cos = px.bar(df_ok, x="Modelo", y="Cosseno Sim", color="Provedor",
                                         template=tmpl, color_discrete_sequence=palette,
                                         text="Cosseno Sim")
                        fig_cos.update_traces(textposition="outside", texttemplate="%{text:.3f}")
                        fig_cos.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                              yaxis_range=[0, 1.1], showlegend=False)
                        st.plotly_chart(fig_cos, use_container_width=True)
                    
                    c3, c4 = st.columns(2)
                    with c3:
                        st.subheader("Custo por Modelo (USD)")
                        fig_cost = px.bar(df_ok, x="Modelo", y="Custo (USD)", color="Provedor",
                                          template=tmpl, color_discrete_sequence=palette,
                                          text="Custo (USD)")
                        fig_cost.update_traces(textposition="outside", texttemplate="$%{text:.6f}")
                        fig_cost.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                               showlegend=False)
                        st.plotly_chart(fig_cost, use_container_width=True)
                    
                    with c4:
                        st.subheader("Latência (segundos)")
                        fig_lat = px.bar(df_ok, x="Modelo", y="Latência (s)", color="Provedor",
                                         template=tmpl, color_discrete_sequence=palette,
                                         text="Latência (s)")
                        fig_lat.update_traces(textposition="outside", texttemplate="%{text}s")
                        fig_lat.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                              showlegend=False)
                        st.plotly_chart(fig_lat, use_container_width=True)
                    
                    # Scatter Custo vs Qualidade
                    st.subheader("Custo-Benefício (Custo vs Precisão)")
                    fig2 = px.scatter(df_ok, x="Custo (USD)", y="Levenshtein Sim (%)",
                                     size="Latência (s)", color="Modelo", text="Modelo",
                                     template=tmpl, color_discrete_sequence=palette,
                                     size_max=50)
                    fig2.update_traces(textposition="top center")
                    fig2.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                       height=500)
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
                        
                        fig3.add_trace(go.Scatterpolar(
                            r=[row["Levenshtein Sim (%)"], row["Cosseno Sim"] * 100, vel, eco, latex_s],
                            theta=["Levenshtein", "Cosseno", "Velocidade", "Economia", "LaTeX"],
                            fill="toself",
                            name=row["Modelo"].split("/")[-1],
                            line=dict(color=palette[idx % len(palette)])
                        ))
                    
                    fig3.update_layout(
                        polar=dict(
                            bgcolor="rgba(0,0,0,0)",
                            radialaxis=dict(range=[0, 100], showticklabels=True)
                        ),
                        plot_bgcolor="rgba(0,0,0,0)",
                        paper_bgcolor="rgba(0,0,0,0)",
                        template=tmpl,
                        height=550,
                        legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5)
                    )
                    st.plotly_chart(fig3, use_container_width=True)
                    
                    st.subheader("Score Individual")
                    gauge_cols = st.columns(len(df_ok))
                    for i, (_, row) in enumerate(df_ok.iterrows()):
                        with gauge_cols[i]:
                            score = row["Levenshtein Sim (%)"]
                            fig_g = go.Figure(go.Indicator(
                                mode="gauge+number",
                                value=score,
                                title={"text": row["Modelo"].split("/")[-1], "font": {"size": 14}},
                                gauge={
                                    "axis": {"range": [0, 100]},
                                    "bar": {"color": palette[i % len(palette)]},
                                    "bgcolor": "rgba(0,0,0,0)",
                                    "steps": [
                                        {"range": [0, 40], "color": "rgba(239, 68, 68, 0.2)"},
                                        {"range": [40, 70], "color": "rgba(245, 158, 11, 0.2)"},
                                        {"range": [70, 100], "color": "rgba(16, 185, 129, 0.2)"}
                                    ]
                                },
                                number={"suffix": "%"}
                            ))
                            fig_g.update_layout(height=250, paper_bgcolor="rgba(0,0,0,0)",
                                                font={"color": "#e0e0e0" if dark_mode else "#1a1a2e"})
                            st.plotly_chart(fig_g, use_container_width=True)
                elif not df_ok.empty:
                    st.info("Selecione 2 ou mais modelos para ver o gráfico radar.")
            
            with tab_table:
                st.subheader("Resultados Completos")
                st.dataframe(df, use_container_width=True, height=400)
                
                col_csv, col_json = st.columns(2)
                with col_csv:
                    st.download_button("Exportar CSV", df.to_csv(index=False),
                                       "benchmark_resultados.csv", "text/csv", use_container_width=False)
                with col_json:
                    st.download_button("Exportar JSON", df.to_json(orient="records", indent=2),
                                       "benchmark_resultados.json", "application/json", use_container_width=False)
            
            with tab_llm_outputs:
                st.subheader("Conteúdo Gerado pelos Modelos")
                if not df_ok.empty:
                    col_latex, col_excel = st.columns(2)
                    with col_latex:
                        latex_content = gerar_latex_responses(df_ok)
                        st.download_button(
                            label="📄 Exportar LaTeX",
                            data=latex_content,
                            file_name="respostas_llms.tex",
                            mime="text/plain"
                        )
                    with col_excel:
                        excel_data = gerar_excel_responses(df_ok)
                        st.download_button(
                            label="📊 Exportar Excel",
                            data=excel_data,
                            file_name="respostas_llms.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                    
                    st.markdown("---")
                    
                    for _, row in df_ok.iterrows():
                        with st.expander(f"Resultado: {row['Modelo']}", expanded=True):
                            st.markdown(row["Resultado"])
                else:
                    st.info("Nenhum resultado com sucesso para exibir.")
            
            with tab_detail:
                if not df_ok.empty:
                    st.subheader("Ranking Final")
                    ranking = df_ok.sort_values("Levenshtein Sim (%)", ascending=False).reset_index(drop=True)
                    ranking.index += 1
                    ranking.index.name = "Posição"
                    st.dataframe(ranking[["Modelo", "Levenshtein Sim (%)", "Cosseno Sim", 
                                          "Custo (USD)", "Latência (s)", "LaTeX Válido"]], 
                                 use_container_width=True)
                    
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
                            f"Diferença entre melhor e pior modelo: **{diff_lev:.2f}pp** em Levenshtein. "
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
