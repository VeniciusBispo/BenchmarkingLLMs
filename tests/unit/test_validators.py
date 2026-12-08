"""
Testes unitários para validadores.
"""

import pytest

from src.exceptions import ValidationError
from src.utils.validators import InputValidator


class TestValidateGabarito:
    """Testes para validação de gabarito"""

    def test_valid_gabarito(self):
        """Gabarito válido passa na validação"""
        valid, msg = InputValidator.validate_gabarito(
            "Data: 15/05/2026. Participantes: João, Maria."
        )
        assert valid is True
        assert msg == "OK"

    def test_empty_gabarito(self):
        """Gabarito vazio deve falhar"""
        valid, msg = InputValidator.validate_gabarito("")
        assert valid is False
        assert "vazio" in msg.lower()

    def test_gabarito_too_short(self):
        """Gabarito muito curto deve falhar"""
        valid, msg = InputValidator.validate_gabarito("short")
        assert valid is False

    def test_gabarito_too_long(self):
        """Gabarito muito longo deve falhar"""
        long_text = "a" * (InputValidator.MAX_GABARITO_LENGTH + 1)
        valid, msg = InputValidator.validate_gabarito(long_text)
        assert valid is False


class TestValidateModels:
    """Testes para validação de modelos"""

    def test_valid_models(self):
        """Modelos válidos passam na validação"""
        models = [
            "groq/openai/gpt-oss-120b",
            "gemini/gemini-3.5-flash-lite",
        ]
        valid, msg = InputValidator.validate_models(models)
        assert valid is True

    def test_dynamic_nvidia_models_are_validated_against_discovered_catalog(self):
        model = "nvidia_nim/meta/example-instruct"
        valid, msg = InputValidator.validate_models(
            [model], allowed_models=[model]
        )
        assert valid is True
        assert msg == "OK"

    def test_dynamic_nvidia_model_not_in_catalog_is_rejected(self):
        valid, msg = InputValidator.validate_models(
            ["nvidia_nim/meta/unlisted-model"],
            allowed_models=["nvidia_nim/meta/listed-model"],
        )
        assert valid is False
        assert "Modelo inválido" in msg

    def test_models_are_limited_to_configured_providers(self):
        models = InputValidator.models_for_configured_apis(
            {"gemini": True, "groq": False, "openai": False, "maritaca": False}
        )
        assert models == ["gemini/gemini-3.5-flash-lite"]

    def test_no_models_when_no_provider_is_configured(self):
        assert InputValidator.models_for_configured_apis({}) == []

    def test_empty_models(self):
        """Lista vazia deve falhar"""
        valid, msg = InputValidator.validate_models([])
        assert valid is False

    def test_invalid_model(self):
        """Modelo inválido deve falhar"""
        valid, msg = InputValidator.validate_models(["invalid/model"])
        assert valid is False

    def test_not_list(self):
        """Deve ser lista"""
        valid, msg = InputValidator.validate_models("not a list")
        assert valid is False


class TestValidateAPIKey:
    """Testes para validação de API key"""

    def test_valid_api_key(self):
        """Chave válida passa na validação"""
        valid, msg = InputValidator.validate_api_key("sk-1234567890abcdefghij")
        assert valid is True

    def test_empty_api_key(self):
        """Chave vazia deve falhar"""
        valid, msg = InputValidator.validate_api_key("")
        assert valid is False

    def test_api_key_too_short(self):
        """Chave muito curta deve falhar"""
        valid, msg = InputValidator.validate_api_key("short")
        assert valid is False

    def test_api_key_with_spaces(self):
        """Chave com espaços deve falhar"""
        valid, msg = InputValidator.validate_api_key("sk-1234 5678 9012")
        assert valid is False
