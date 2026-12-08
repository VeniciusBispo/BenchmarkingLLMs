"""
Validação robusta de inputs do sistema.
"""

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from src.exceptions import ValidationError


class InputValidator:
    """Validador de inputs do sistema"""

    MAX_FILE_SIZE_MB = 10
    MIN_GABARITO_LENGTH = 10
    MAX_GABARITO_LENGTH = 100000

    VALID_MODELS = [
        "groq/openai/gpt-oss-120b",
        "groq/qwen/qwen3.8-27b",
        "gemini/gemini-3.5-flash-lite",
        "openai/gpt-4o-mini",
        "maritaca/sabia-3",
    ]

    @classmethod
    def models_for_configured_apis(cls, configured_apis: Dict[str, bool]) -> List[str]:
        """Retorna modelos cadastrados apenas para provedores com chave configurada."""
        return [
            model
            for model in cls.VALID_MODELS
            if configured_apis.get(model.split("/", 1)[0], False)
        ]

    @staticmethod
    def validate_pdf(file_path: str) -> Tuple[bool, str]:
        """
        Valida arquivo PDF.

        Verifica:
        - Existência
        - Tamanho
        - Extensão
        - Permissões
        """

        try:
            path = Path(file_path)

            # Existe?
            if not path.exists():
                return False, f"Arquivo não encontrado: {file_path}"

            # É arquivo?
            if not path.is_file():
                return False, f"Não é um arquivo: {file_path}"

            # Tamanho?
            size_mb = path.stat().st_size / (1024 * 1024)
            if size_mb > InputValidator.MAX_FILE_SIZE_MB:
                return (
                    False,
                    f"Arquivo muito grande: {size_mb:.1f}MB (máx: {InputValidator.MAX_FILE_SIZE_MB}MB)",
                )

            # Extensão?
            if path.suffix.lower() != ".pdf":
                return False, f"Extensão inválida: {path.suffix}"

            # Permissões?
            if not os.access(file_path, os.R_OK):
                return False, "Sem permissão para ler arquivo"

            return True, "OK"

        except Exception as e:
            return False, f"Erro ao validar PDF: {str(e)}"

    @staticmethod
    def validate_gabarito(text: str) -> Tuple[bool, str]:
        """Valida gabarito"""

        if not text:
            return False, "Gabarito não pode estar vazio"

        if len(text) < InputValidator.MIN_GABARITO_LENGTH:
            return (
                False,
                f"Gabarito muito curto (mín: {InputValidator.MIN_GABARITO_LENGTH} chars)",
            )

        if len(text) > InputValidator.MAX_GABARITO_LENGTH:
            return (
                False,
                f"Gabarito muito longo (máx: {InputValidator.MAX_GABARITO_LENGTH} chars)",
            )

        return True, "OK"

    @staticmethod
    def validate_models(
        models: list, allowed_models: Optional[List[str]] = None
    ) -> Tuple[bool, str]:
        """Valida lista de modelos"""

        if not models:
            return False, "Selecione pelo menos um modelo"

        if not isinstance(models, list):
            return False, "Modelos deve ser uma lista"

        valid_models = InputValidator.VALID_MODELS if allowed_models is None else allowed_models
        for model in models:
            if model not in valid_models:
                return False, f"Modelo inválido: {model}"

        return True, "OK"

    @staticmethod
    def validate_api_key(key: str) -> Tuple[bool, str]:
        """Valida chave de API"""

        if not key or not key.strip():
            return False, "Chave de API não pode estar vazia"

        if len(key) < 10:
            return False, "Chave de API muito curta"

        if len(key) > 1000:
            return False, "Chave de API muito longa"

        # Não deve conter espaços
        if " " in key:
            return False, "Chave de API não pode conter espaços"

        return True, "OK"
