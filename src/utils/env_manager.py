"""
Gerenciamento seguro de variáveis de ambiente.
"""

import os
import sys
from pathlib import Path
from typing import Dict, Optional

from dotenv import load_dotenv, set_key

from src.logger import logger


class EnvManager:
    """Gerenciador de variáveis de ambiente"""

    ENV_PATH = Path(".env")
    SENSITIVE_KEYS = {
        "GEMINI_API_KEY",
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "MARITACA_API_KEY",
        "ANTHROPIC_API_KEY",
        "NVIDIA_NIM_API_KEY",
    }

    @classmethod
    def load(cls):
        """Carrega variáveis de .env"""
        load_dotenv(dotenv_path=cls.ENV_PATH, override=True)
        logger.info("Environment variables loaded from .env")

    @classmethod
    def get(cls, key: str, default: Optional[str] = None) -> Optional[str]:
        """
        Obtém valor de variável de ambiente.
        Verifica primeiro o st.session_state (seguro por sessão no Streamlit).
        Nunca expõe chaves sensíveis em logs.
        """
        # Tenta ler do st.session_state para isolamento por sessão do usuário.
        # Só faz isso quando o Streamlit está realmente carregado (evita
        # warnings e custo de import no servidor FastAPI/CLI).
        if "streamlit" in sys.modules:
            try:
                import streamlit as st

                if key in st.session_state and st.session_state[key]:
                    return str(st.session_state[key])
            except Exception:
                pass

        value = os.getenv(key, default)

        if value and key in cls.SENSITIVE_KEYS:
            logger.debug(f"Retrieved sensitive key: {key}")
        else:
            logger.debug(f"Retrieved key: {key}={value}")

        return value

    @classmethod
    def set(cls, key: str, value: str, persist: bool = False) -> bool:
        """
        Salva variável de ambiente de forma segura.

        Em chaves sensíveis, o padrão é manter apenas em memória (isolamento por
        sessão do Streamlit). O servidor FastAPI usa persist=True para gravar no
        .env e manter as chaves após reiniciar o processo.
        """

        if not key or not value:
            logger.warning(f"Cannot set empty key/value: {key}")
            return False

        try:
            # Limpa valor
            clean_value = value.strip().replace('"', "").replace("'", "")

            if key in cls.SENSITIVE_KEYS:
                # Tenta manter também no session_state do Streamlit, quando disponível.
                if "streamlit" in sys.modules:
                    try:
                        import streamlit as st

                        st.session_state[key] = clean_value
                    except Exception:
                        # Fora do runtime do Streamlit (FastAPI/CLI) isso é esperado.
                        pass

                # Sempre disponibiliza para threads async, que perdem o contexto
                # do st.session_state.
                os.environ[key] = clean_value

                if persist:
                    set_key(str(cls.ENV_PATH), key, clean_value)
                    logger.info(f"Saved sensitive key to .env and os.environ: {key}")
                else:
                    logger.info(f"Saved sensitive key to session state and os.environ: {key}")

                return True
            else:
                # Salva não-sensíveis em memória e no arquivo .env
                os.environ[key] = clean_value
                set_key(str(cls.ENV_PATH), key, clean_value)
                return True

        except Exception as e:
            logger.error(f"Failed to set key {key}: {e}", exc_info=True)
            return False

    @classmethod
    def _is_usable_key(cls, value: Optional[str]) -> bool:
        """Considera placeholders do .env.example como chave não configurada."""
        if not value:
            return False
        value = str(value).strip()
        return bool(value) and not value.startswith("your_")

    @classmethod
    def get_configured_apis(cls) -> Dict[str, bool]:
        """Retorna quais APIs estão configuradas"""
        return {
            "gemini": cls._is_usable_key(cls.get("GEMINI_API_KEY")),
            "groq": cls._is_usable_key(cls.get("GROQ_API_KEY")),
            "openai": cls._is_usable_key(cls.get("OPENAI_API_KEY")),
            "maritaca": cls._is_usable_key(cls.get("MARITACA_API_KEY")),
            "nvidia_nim": cls._is_usable_key(cls.get("NVIDIA_NIM_API_KEY")),
        }

    @classmethod
    def get_configured_count(cls) -> int:
        """Retorna número de APIs configuradas"""
        return sum(1 for v in cls.get_configured_apis().values() if v)


# Instância global
env_manager = EnvManager()
