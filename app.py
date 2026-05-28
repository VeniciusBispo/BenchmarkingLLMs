import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import asyncio
import os
import json
import logging
import warnings
import time
import io
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["LITELLM_LOG"] = "ERROR"
warnings.filterwarnings("ignore")
logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("litellm").setLevel(logging.ERROR)

from dotenv import load_dotenv, set_key
load_dotenv()

from src.orchestrator import orchestrator
from src.ingestion import ingestor
from src.evaluator import evaluator
from src.validator import validator
from src.renderer import renderer

st.set_page_config(
    page_title="LLM Benchmarking Pro",
    layout="wide",
    page_icon="🚀",
    initial_sidebar_state="expanded"
)

def inject_css(dark_mode=False):
    bg_color = "#0e1117" if dark_mode else "#f0f2f6"
    card_bg = "#1a1f2e" if dark_mode else "#ffffff"
    text_color = "#e0e0e0" if dark_mode else "#1a1a2e"
    sidebar_bg = "linear-gradient(180deg, #1a1f2e 0%, #0d1117 100%)" if dark_mode else "linear-gradient(180deg, #2e3b4e 0%, #1a2433 100%)"
    accent = "#00d4ff"
    
    st.markdown(f"""
    <style>
    .stApp {{
        background-color: {bg_color};
        color: {text_color};
    }}
    [data-testid="stSidebar"] {{
        background-image: {sidebar_bg};
    }}
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] div {{
        color: white !important;
    }}
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {{
        color: {accent} !important;
    }}
    .stButton>button {{
        background: linear-gradient(135deg, {accent}, #0072ff);
        color: white;
        border-radius: 12px;
        border: none;
        padding: 12px 28px;
        font-weight: 700;
        font-size: 1rem;
        transition: all 0.3s ease;
        box-shadow: 0 4px 15px rgba(0, 212, 255, 0.2);
    }}
    .stButton>button:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(0, 212, 255, 0.4);
    }}
    .metric-card {{
        background: {card_bg};
        padding: 24px;
        border-radius: 16px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.08);
        border-left: 4px solid {accent};
        margin-bottom: 16px;
    }}
    .status-badge {{
        display: inline-block;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
    }}
    .badge-ok {{ background: #10b981; color: white; }}
    .badge-fail {{ background: #ef4444; color: white; }}
    .header-gradient {{
        background: linear-gradient(135deg, {accent}, #0072ff, #7c3aed);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
    }}
    div.stProgress > div > div > div > div {{
        background: linear-gradient(90deg, {accent}, #0072ff);
    }}
    </style>
    """, unsafe_allow_html=True)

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

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")

def save_key_to_env(key_name, key_value):
    if key_value:
        clean = key_value.strip().replace('"', '').replace("'", "")
        os.environ[key_name] = clean
        try:
            set_key(ENV_PATH, key_name, clean)
        except Exception:
            pass
        return True
    return False

def get_saved_key(key_name):
    val = os.getenv(key_name, "")
    if val and "your_" not in val:
        return val
    return ""

CONFIRMED_FREE_MODELS = [
    "groq/llama-3.3-70b-versatile",
    "groq/llama-3.1-8b-instant",
    "gemini/gemini-2.5-flash",
]

with st.sidebar:
    dark_mode = st.toggle("Modo Escuro", value=True)
    inject_css(dark_mode)
    
    st.markdown("---")
    
    st.header("Chaves API")
    
    with st.expander("Configurar Provedores", expanded=False):
        st.caption("As chaves sao salvas automaticamente no .env")
        
        st.markdown("[Obter Gemini Key](https://aistudio.google.com/app/apikey)")
        k_gemini = st.text_input("Gemini Key", type="password", value=get_saved_key("GEMINI_API_KEY"))
        if save_key_to_env("GEMINI_API_KEY", k_gemini):
            st.caption("Gemini configurada")
        
        st.markdown("[Obter Groq Key](https://console.groq.com/keys)")
        k_groq = st.text_input("Groq Key", type="password", value=get_saved_key("GROQ_API_KEY"))
        if save_key_to_env("GROQ_API_KEY", k_groq):
            st.caption("Groq configurada")
        
        st.markdown("[Obter OpenAI Key](https://platform.openai.com/api-keys)")
        k_openai = st.text_input("OpenAI Key", type="password", value=get_saved_key("OPENAI_API_KEY"))
        if save_key_to_env("OPENAI_API_KEY", k_openai):
            st.caption("OpenAI configurada")
        
        st.markdown("[Obter Maritaca Key](https://chat.maritaca.ai/)")
        k_maritaca = st.text_input("Maritaca Key", type="password", value=get_saved_key("MARITACA_API_KEY"))
        if save_key_to_env("MARITACA_API_KEY", k_maritaca):
            st.caption("Maritaca configurada")
        
        if st.button("Salvar Chaves"):
            st.success("Chaves salvas no .env!")
    
    st.markdown("---")
    
    st.header("Modelos")
    
    all_models = CONFIRMED_FREE_MODELS.copy()
    if get_saved_key("OPENAI_API_KEY"):
        all_models.append("openai/gpt-4o-mini")
    if get_saved_key("MARITACA_API_KEY"):
        all_models.append("maritaca/sabia-3")
    
    selected_models = st.multiselect(
        "Selecione os Modelos",
        all_models,
        default=CONFIRMED_FREE_MODELS
    )
    
    st.caption("Modelos marcados foram testados e confirmados como funcionais.")

st.markdown('<h1 class="header-gradient">LLM Benchmarking Pro</h1>', unsafe_allow_html=True)
st.caption("Sistema de Benchmarking para Extracao de ATAs Departamentais | TCC")

col_m1, col_m2, col_m3 = st.columns(3)
with col_m1:
    st.metric("Modelos Selecionados", len(selected_models))
with col_m2:
    st.metric("Provedores Ativos", len(set(m.split("/")[0] for m in selected_models)))
with col_m3:
    keys_ok = sum(1 for k in ["GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "MARITACA_API_KEY"] if get_saved_key(k))
    st.metric("APIs Configuradas", f"{keys_ok}/4")

st.markdown("---")

col_file, col_gabarito = st.columns([1, 1])

with col_file:
    st.subheader("Documento Fonte")
    uploaded_pdf = st.file_uploader("Upload da ATA em PDF", type="pdf")

with col_gabarito:
    st.subheader("Gabarito (Gold Standard)")
    gabarito_text = st.text_area(
        "Texto esperado para extracao",
        height=180,
        placeholder="Copie aqui a descricao exata que o modelo deve extrair..."
    )

st.markdown("---")

if st.button("Iniciar Benchmarking", use_container_width=False, width='stretch'):
    api_keys = ["GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "MARITACA_API_KEY"]
    if not any(get_saved_key(k) for k in api_keys):
        st.error("Nenhuma API Key configurada! Adicione pelo menos uma na barra lateral.")
    elif not uploaded_pdf or not gabarito_text:
        st.error("Faca o upload do PDF e preencha o gabarito antes de iniciar.")
    elif not selected_models:
        st.error("Selecione pelo menos um modelo na barra lateral.")
    else:
        os.makedirs("temp", exist_ok=True)
        temp_path = os.path.join("temp", uploaded_pdf.name)
        with open(temp_path, "wb") as f:
            f.write(uploaded_pdf.getbuffer())

        results = []
        progress = st.progress(0, text="Iniciando pipeline...")
        
        async def run_benchmark():
            with st.status("Pipeline de Benchmarking em Execucao...", expanded=True) as status:
                st.write("Passo 1/3: Extraindo texto do PDF...")
                text_ata = ingestor.extract_text(temp_path)
                st.write(f"Texto extraido: {len(text_ata)} caracteres")
                
                total = len(selected_models)
                for i, model in enumerate(selected_models):
                    st.write(f"Passo 2/3: Processando {model}...")
                    start_t = time.time()
                    
                    try:
                        response = await orchestrator.processar_ata(text_ata, model)
                    except Exception as e:
                        response = {"status": "error", "error": str(e)}
                    
                    elapsed = time.time() - start_t
                    
                    if response["status"] == "success":
                        content = response["content"]
                        extracted = content
                        
                        st.write(f"Passo 3/3: Calculando metricas para {model}...")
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
                            "Latencia (s)": round(elapsed, 2),
                            "LaTeX Valido": "Sim" if val.get("status") == "Success" else "Nao",
                            "Identico": "Sim" if metrics.get("is_identical", False) else "Nao",
                            "Resultado": content,
                            "Status": "Sucesso"
                        })
                if not df_ok.empty:
                    st.error(f"Falha em {model}: {error_msg[:200]}")
                    results.append({
                        "Modelo": model,
                        "Provedor": model.split("/")[0].upper(),
                        "Levenshtein Sim (%)": 0,
                        "Cosseno Sim": 0,
                        "Custo (USD)": 0,
                        "Latencia (s)": round(elapsed, 2),
                        "LaTeX Valido": "N/A",
                        "Identico": "N/A",
                        "Resultado": "Falha na execucao",
                        "Status": "Falha"
                    })
                
                progress.progress((i + 1) / total, text=f"Processado {i+1}/{total} modelos")
                
                status.update(label="Pipeline Concluido!", state="complete")
        
        asyncio.run(run_benchmark())

        if results:
            df = pd.DataFrame(results)
            df_ok = df[df["Status"] == "Sucesso"]
            df_fail = df[df["Status"] == "Falha"]
            
            st.markdown("---")
            st.markdown('<h2 class="header-gradient">Resultados do Benchmarking</h2>', unsafe_allow_html=True)
            
            if not df_ok.empty:
                best_idx = df_ok["Levenshtein Sim (%)"].idxmax()
                best_model = df_ok.loc[best_idx, "Modelo"]
                best_lev = df_ok.loc[best_idx, "Levenshtein Sim (%)"]
                best_cos = df_ok.loc[best_idx, "Cosseno Sim"]
                cheapest_idx = df_ok["Custo (USD)"].idxmin()
                cheapest = df_ok.loc[cheapest_idx, "Modelo"]
                fastest_idx = df_ok["Latencia (s)"].idxmin()
                fastest = df_ok.loc[fastest_idx, "Modelo"]
                
                r1, r2, r3, r4 = st.columns(4)
                r1.metric("Modelos Testados", f"{len(df_ok)}/{len(df)}")
                r2.metric("Melhor Precisao", f"{best_lev}%", best_model.split('/')[-1])
                r3.metric("Mais Barato", f"${df_ok.loc[cheapest_idx, 'Custo (USD)']:.6f}", cheapest.split('/')[-1])
                r4.metric("Mais Rapido", f"{df_ok.loc[fastest_idx, 'Latencia (s)']}s", fastest.split('/')[-1])
            
            st.markdown("---")
            
            tab_cards, tab_charts, tab_radar, tab_table, tab_llm_outputs, tab_detail = st.tabs([
                "Cards", "Graficos", "Radar", "Tabela", "Respostas das LLMs", "Analise Detalhada"
            ])
            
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
                                <p>Latencia: <strong>{row['Latencia (s)']}s</strong></p>
                                <p>LaTeX: <strong>{row['LaTeX Valido']}</strong></p>
                            </div>
                            """, unsafe_allow_html=True)
                
                if not df_fail.empty:
                    st.markdown("#### Modelos com Falha")
                    for _, row in df_fail.iterrows():
                        st.error(f"{row['Modelo']} - Latencia: {row['Latencia (s)']}s")
            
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
                        st.plotly_chart(fig1, width='stretch')
                    
                    with c2:
                        st.subheader("Similaridade de Cosseno")
                        fig_cos = px.bar(df_ok, x="Modelo", y="Cosseno Sim", color="Provedor",
                                         template=tmpl, color_discrete_sequence=palette,
                                         text="Cosseno Sim")
                        fig_cos.update_traces(textposition="outside", texttemplate="%{text:.3f}")
                        fig_cos.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                              yaxis_range=[0, 1.1], showlegend=False)
                        st.plotly_chart(fig_cos, width='stretch')
                    
                    c3, c4 = st.columns(2)
                    with c3:
                        st.subheader("Custo por Modelo (USD)")
                        fig_cost = px.bar(df_ok, x="Modelo", y="Custo (USD)", color="Provedor",
                                          template=tmpl, color_discrete_sequence=palette,
                                          text="Custo (USD)")
                        fig_cost.update_traces(textposition="outside", texttemplate="$%{text:.6f}")
                        fig_cost.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                               showlegend=False)
                        st.plotly_chart(fig_cost, width='stretch')
                    
                    with c4:
                        st.subheader("Latencia (segundos)")
                        fig_lat = px.bar(df_ok, x="Modelo", y="Latencia (s)", color="Provedor",
                                         template=tmpl, color_discrete_sequence=palette,
                                         text="Latencia (s)")
                        fig_lat.update_traces(textposition="outside", texttemplate="%{text}s")
                        fig_lat.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                              showlegend=False)
                        st.plotly_chart(fig_lat, width='stretch')
                    
                    # Scatter Custo vs Qualidade
                    st.subheader("Custo-Beneficio (Custo vs Precisao)")
                    fig2 = px.scatter(df_ok, x="Custo (USD)", y="Levenshtein Sim (%)",
                                     size="Latencia (s)", color="Modelo", text="Modelo",
                                     template=tmpl, color_discrete_sequence=palette,
                                     size_max=50)
                    fig2.update_traces(textposition="top center")
                    fig2.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                                       height=500)
                    st.plotly_chart(fig2, width='stretch')
            
            with tab_radar:
                if not df_ok.empty and len(df_ok) > 1:
                    st.subheader("Comparacao Multidimensional")
                    fig3 = go.Figure()
                    max_lat = df_ok["Latencia (s)"].max() if df_ok["Latencia (s)"].max() > 0 else 1
                    max_cost = df_ok["Custo (USD)"].max() if df_ok["Custo (USD)"].max() > 0 else 1
                    
                    for idx, (_, row) in enumerate(df_ok.iterrows()):
                        vel = (1 - row["Latencia (s)"] / max_lat) * 100 if max_lat > 0 else 50
                        eco = (1 - row["Custo (USD)"] / max_cost) * 100 if max_cost > 0 else 50
                        latex_s = 100 if row["LaTeX Valido"] == "Sim" else 0
                        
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
                    st.plotly_chart(fig3, width='stretch')
                    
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
                            st.plotly_chart(fig_g, width='stretch')
                elif not df_ok.empty:
                    st.info("Selecione 2 ou mais modelos para ver o grafico radar.")
            
            with tab_table:
                st.subheader("Resultados Completos")
                st.dataframe(df, width='stretch', height=400)
                
                col_csv, col_json = st.columns(2)
                with col_csv:
                    st.download_button("Exportar CSV", df.to_csv(index=False),
                                       "benchmark_resultados.csv", "text/csv", use_container_width=False)
                with col_json:
                    st.download_button("Exportar JSON", df.to_json(orient="records", indent=2),
                                       "benchmark_resultados.json", "application/json", use_container_width=False)
            
            with tab_llm_outputs:
                st.subheader("Conteudo Gerado pelos Modelos")
                if not df_ok.empty:
                    # Botoes de Download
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
                    ranking.index.name = "Posicao"
                    st.dataframe(ranking[["Modelo", "Levenshtein Sim (%)", "Cosseno Sim", 
                                          "Custo (USD)", "Latencia (s)", "LaTeX Valido"]], 
                                 width='stretch')
                    
                    st.subheader("Conclusao Automatica")
                    best_r = ranking.iloc[0]
                    st.success(
                        f"O modelo **{best_r['Modelo']}** obteve a melhor performance com "
                        f"**{best_r['Levenshtein Sim (%)']}%** de similaridade Levenshtein e "
                        f"**{best_r['Cosseno Sim']}** de similaridade de cosseno, "
                        f"com custo de **${best_r['Custo (USD)']:.6f}** e "
                        f"latencia de **{best_r['Latencia (s)']}s**."
                    )
                    
                    if len(ranking) > 1:
                        worst_r = ranking.iloc[-1]
                        diff_lev = best_r["Levenshtein Sim (%)"] - worst_r["Levenshtein Sim (%)"]
                        st.info(
                            f"Diferenca entre melhor e pior modelo: **{diff_lev:.2f}pp** em Levenshtein. "
                            f"O modelo mais economico foi **{df_ok.loc[cheapest_idx, 'Modelo']}** "
                            f"e o mais rapido foi **{df_ok.loc[fastest_idx, 'Modelo']}**."
                        )
