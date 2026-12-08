"""
Sidebar reutilizável da aplicação.
Centraliza configuração de APIs, seleção de modelos e inputs de benchmark.
"""

import streamlit as st

from src.logger import logger
from src.utils.env_manager import env_manager
from src.utils.validators import InputValidator


def render_sidebar() -> str:
    """Renderiza sidebar e retorna página selecionada"""

    log = logger.getChild("sidebar")

    with st.sidebar:
        # Logo
        st.title("🚀 LLM Benchmarking")
        st.caption("v1.0.0 | Sistema de Benchmarking de ATAs")

        st.divider()

        # Seção 1: Configuração
        with st.expander("⚙️ Configuração", expanded=True):
            col_theme, col_info = st.columns([3, 1])
            with col_theme:
                dark_mode = st.toggle("🌓 Modo Escuro", value=True, key="sidebar_dark_mode")
            st.session_state.dark_mode = dark_mode
            log.debug("Dark mode toggled", extra={"dark_mode": dark_mode})

            st.subheader("🔑 API Keys", divider=True)
            st.info(
                "As chaves são salvas apenas na sessão temporária do seu navegador "
                "para sua proteção."
            )

            # Gemini
            with st.container(border=True):
                st.markdown("[📚 Gemini (Grátis)](https://aistudio.google.com/app/apikey)")
                gemini_key = st.text_input(
                    "Chave Gemini",
                    type="password",
                    value=env_manager.get("GEMINI_API_KEY") or "",
                    key="sidebar_gemini_key",
                )
                if gemini_key:
                    valid, msg = InputValidator.validate_api_key(gemini_key)
                    if valid:
                        if env_manager.set("GEMINI_API_KEY", gemini_key):
                            st.success("✓ Configurada")
                            log.info("Gemini API key configured")
                        else:
                            st.error("Erro ao configurar chave")
                    else:
                        st.error(msg)

            # Groq
            with st.container(border=True):
                st.markdown("[📚 Groq (Grátis)](https://console.groq.com/keys)")
                groq_key = st.text_input(
                    "Chave Groq",
                    type="password",
                    value=env_manager.get("GROQ_API_KEY") or "",
                    key="sidebar_groq_key",
                )
                if groq_key:
                    valid, msg = InputValidator.validate_api_key(groq_key)
                    if valid:
                        if env_manager.set("GROQ_API_KEY", groq_key):
                            st.success("✓ Configurada")
                            log.info("Groq API key configured")
                        else:
                            st.error("Erro ao configurar chave")
                    else:
                        st.error(msg)

            # OpenAI
            with st.container(border=True):
                st.markdown("[📚 OpenAI](https://platform.openai.com/api-keys)")
                openai_key = st.text_input(
                    "Chave OpenAI",
                    type="password",
                    value=env_manager.get("OPENAI_API_KEY") or "",
                    key="sidebar_openai_key",
                )
                if openai_key:
                    valid, msg = InputValidator.validate_api_key(openai_key)
                    if valid:
                        if env_manager.set("OPENAI_API_KEY", openai_key):
                            st.success("✓ Configurada")
                            log.info("OpenAI API key configured")
                        else:
                            st.error("Erro ao configurar chave")
                    else:
                        st.error(msg)

            # Maritaca
            with st.container(border=True):
                st.markdown("[📚 Maritaca](https://chat.maritaca.ai/)")
                maritaca_key = st.text_input(
                    "Chave Maritaca",
                    type="password",
                    value=env_manager.get("MARITACA_API_KEY") or "",
                    key="sidebar_maritaca_key",
                )
                if maritaca_key:
                    valid, msg = InputValidator.validate_api_key(maritaca_key)
                    if valid:
                        if env_manager.set("MARITACA_API_KEY", maritaca_key):
                            st.success("✓ Configurada")
                            log.info("Maritaca API key configured")
                        else:
                            st.error("Erro ao configurar chave")
                    else:
                        st.error(msg)

        st.divider()

        # Seção 2: Benchmark Setup
        with st.expander("🎯 Setup de Benchmark", expanded=True):
            st.subheader("Selecionar Modelos")

            # Modelos disponíveis (espaço reservado para integração com config)
            available_models = InputValidator.VALID_MODELS

            selected_models = st.multiselect(
                "Modelos para Testar",
                available_models,
                default=available_models[:3],
                help="Selecione pelo menos 1 modelo",
                key="sidebar_selected_models",
            )

            if selected_models:
                st.session_state.selected_models = selected_models
                log.debug(
                    "Models selected",
                    extra={"models_count": len(selected_models)},
                )

            st.divider()

            st.subheader("Arquivo & Gabarito")
            uploaded_pdf = st.file_uploader(
                "📄 Upload da ATA (PDF)", type="pdf", help="Máximo 10MB", key="sidebar_uploaded_pdf"
            )

            gabarito_text = st.text_area(
                "📝 Gabarito (Esperado)",
                height=120,
                placeholder="Cole aqui o texto esperado...",
                help="Mínimo 10 caracteres",
                key="sidebar_gabarito_text",
            )

        st.divider()

        # Seção 3: Status & Ação
        apis_configured = env_manager.get_configured_apis()
        apis_ok = sum(1 for v in apis_configured.values() if v)

        col1, col2 = st.columns(2)
        with col1:
            st.metric("APIs", f"{apis_ok}/4", delta="✓" if apis_ok > 0 else "✗")
        with col2:
            st.metric(
                "Modelos",
                len(st.session_state.get("selected_models", [])),
            )

        st.divider()

        # Validação e Botão
        validation_ok, validation_msg = _validate_inputs(
            uploaded_pdf, gabarito_text, selected_models, apis_ok
        )

        if st.button(
            "🚀 Iniciar Benchmarking",
            use_container_width=True,
            disabled=not validation_ok,
            type="primary",
        ):
            st.session_state.start_benchmark = True
            st.session_state.benchmark_data = {
                "pdf": uploaded_pdf,
                "gabarito": gabarito_text,
                "models": selected_models,
            }
            # Limpa resultados anteriores para forçar uma nova execução limpa
            if "benchmark_results" in st.session_state:
                del st.session_state["benchmark_results"]
            log.info(
                "Benchmark started",
                extra={
                    "models_count": len(selected_models),
                    "pdf_name": uploaded_pdf.name if uploaded_pdf else "N/A",
                },
            )

        if not validation_ok:
            st.caption(f"⚠️ {validation_msg}")

        st.divider()

        # Footer
        st.caption("Desenvolvido com ❤️ para TCC")
        st.caption("[GitHub](https://github.com) • [Docs](https://docs)")

    # Retorna seleção de página
    return str(st.session_state.get("current_page", "🏠 Home"))


def _validate_inputs(pdf, gabarito, models, apis_ok) -> tuple:
    """Valida inputs com mensagens claras"""

    log = logger.getChild("sidebar._validate_inputs")

    if apis_ok == 0:
        log.warning("No APIs configured")
        return False, "Configure pelo menos uma API"

    if not models:
        log.warning("No models selected")
        return False, "Selecione pelo menos um modelo"

    if not pdf:
        log.warning("No PDF uploaded")
        return False, "Upload do PDF obrigatório"

    if not gabarito or len(gabarito) < 10:
        log.warning("Invalid gabarito")
        return False, "Gabarito muito curto (mín. 10 chars)"

    log.info("All inputs validated successfully")
    return True, "Tudo pronto!"
