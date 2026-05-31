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
