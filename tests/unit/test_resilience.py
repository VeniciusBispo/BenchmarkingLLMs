import unittest
from unittest.mock import patch, MagicMock, AsyncMock
import litellm
import json

from src.services.resilience import ResilientLLMClient

class TestResilientLLMClient(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.client = ResilientLLMClient(fallback_chain=["model1", "model2"])
        # Speed up tests
        self.client.BACKOFF_STEPS = [0.01, 0.01, 0.01, 0.01, 0.01]

    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    async def test_success_first_try(self, mock_acompletion):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Success"
        mock_response.choices[0].finish_reason = "stop"
        mock_acompletion.return_value = mock_response

        response = await self.client.call_with_resilience(model="original_model", messages=[])
        self.assertEqual(response.choices[0].message.content, "Success")
        self.assertEqual(mock_acompletion.call_count, 1)
        self.assertEqual(mock_acompletion.call_args[1]["model"], "original_model")

    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    @patch("asyncio.sleep", new_callable=AsyncMock)
    async def test_rate_limit_retry(self, mock_sleep, mock_acompletion):
        # 2 failures, 1 success
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Success"
        mock_response.choices[0].finish_reason = "stop"
        
        mock_acompletion.side_effect = [
            litellm.RateLimitError(message="Rate Limit", llm_provider="test", model="test"),
            litellm.RateLimitError(message="Rate Limit", llm_provider="test", model="test"),
            mock_response
        ]

        response = await self.client.call_with_resilience(model="original_model", messages=[])
        self.assertEqual(response.choices[0].message.content, "Success")
        self.assertEqual(mock_acompletion.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)

    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    @patch("asyncio.sleep", new_callable=AsyncMock)
    async def test_fallback_chain(self, mock_sleep, mock_acompletion):
        # Fail 5 times on original, then succeed on fallback 1 (model1)
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Fallback Success"
        mock_response.choices[0].finish_reason = "stop"
        
        side_effects = [litellm.Timeout(message="Timeout", llm_provider="test", model="test")] * 5
        side_effects.append(mock_response)
        
        mock_acompletion.side_effect = side_effects

        response = await self.client.call_with_resilience(model="original_model", messages=[])
        self.assertEqual(response.choices[0].message.content, "Fallback Success")
        self.assertEqual(mock_acompletion.call_count, 6)
        # Check that the 6th call was with model1
        self.assertEqual(mock_acompletion.call_args_list[-1][1]["model"], "model1")

    @patch("src.services.resilience.env_manager.get", return_value="test-key")
    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    async def test_invalid_api_key_fails_fast(self, mock_acompletion, mock_get):
        """Chave inválida não deve ser repetida 5 vezes com backoff."""
        mock_acompletion.side_effect = litellm.BadRequestError(
            message="Invalid API Key", llm_provider="groq", model="groq/original_model"
        )

        with self.assertRaises(litellm.BadRequestError):
            await self.client.call_with_resilience(
                model="groq/original_model",
                messages=[],
                allow_fallback=False
            )

        self.assertEqual(mock_acompletion.call_count, 1)

    @patch("src.services.resilience.env_manager.get", return_value="test-key")
    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    async def test_auth_error_does_not_fall_back(self, mock_acompletion, mock_get):
        """Erro de autenticação no modelo principal deve falhar imediatamente."""
        mock_acompletion.side_effect = litellm.AuthenticationError(
            message="Invalid key", llm_provider="groq", model="groq/original_model"
        )

        with self.assertRaises(litellm.AuthenticationError):
            await self.client.call_with_resilience(
                model="groq/original_model",
                messages=[],
                allow_fallback=True
            )

        self.assertEqual(mock_acompletion.call_count, 1)

    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    async def test_missing_primary_key_fails_fast(self, mock_acompletion):
        """Modelo principal sem chave deve falhar antes de chamar a API."""
        with patch("src.services.resilience.env_manager.get", return_value=None):
            with self.assertRaises(litellm.AuthenticationError):
                await self.client.call_with_resilience(
                    model="groq/original_model",
                    messages=[]
                )

        mock_acompletion.assert_not_called()

    @patch("src.services.resilience.env_manager.get", return_value="nvapi-test-key")
    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    async def test_nvidia_nim_key_is_passed_to_litellm(self, mock_acompletion, _mock_get):
        response = MagicMock()
        response.choices = [MagicMock()]
        response.choices[0].message.content = "OK"
        response.choices[0].finish_reason = "stop"
        mock_acompletion.return_value = response

        await self.client.call_with_resilience(
            model="nvidia_nim/meta/example-instruct",
            messages=[],
            allow_fallback=False,
        )

        self.assertEqual(mock_acompletion.call_args.kwargs["api_key"], "nvapi-test-key")

    @patch("asyncio.sleep", new_callable=AsyncMock)
    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    async def test_skips_unconfigured_fallback(self, mock_acompletion, mock_sleep):
        """Fallbacks sem chave configurada não devem ser chamados."""
        self.client.fallback_chain = ["gemini/gemini-2.5-pro", "groq/model2"]
        self.client.BACKOFF_STEPS = [0.01, 0.01]

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Fallback Success"
        mock_response.choices[0].finish_reason = "stop"

        mock_acompletion.side_effect = [
            litellm.Timeout(message="Timeout", llm_provider="groq", model="groq/original_model"),
            litellm.Timeout(message="Timeout", llm_provider="groq", model="groq/original_model"),
            mock_response,
        ]

        def fake_get(key, default=None):
            if key == "GEMINI_API_KEY":
                return None
            return "test-key"

        with patch("src.services.resilience.env_manager.get", side_effect=fake_get):
            response = await self.client.call_with_resilience(
                model="groq/original_model",
                messages=[]
            )

        self.assertEqual(response.choices[0].message.content, "Fallback Success")

        models_called = [call[1]["model"] for call in mock_acompletion.call_args_list]
        self.assertNotIn("gemini/gemini-2.5-pro", models_called)
        self.assertEqual(models_called[-1], "groq/model2")

    @patch("src.services.resilience.acompletion", new_callable=AsyncMock)
    async def test_json_validation_fix(self, mock_acompletion):
        # Test simple JSON fix
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "```json\n{\"test\": 123}\n```"
        mock_response.choices[0].finish_reason = "stop"
        mock_acompletion.return_value = mock_response

        kwargs = {"model": "test", "response_format": {"type": "json_object"}}
        response = await self.client.call_with_resilience(**kwargs)
        self.assertEqual(response.choices[0].message.content, "{\"test\": 123}")

if __name__ == '__main__':
    unittest.main()
