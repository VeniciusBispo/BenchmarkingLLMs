import asyncio
import time
import json
import os
import uuid
from typing import Any, Dict, List, Optional
import litellm
from litellm import acompletion
from src.logger import logger
from src.config import DEFAULT_FALLBACK_CHAIN
from src.utils.env_manager import env_manager

# Configure litellm global settings if necessary
litellm.drop_params = True

class ResilientLLMClient:
    """
    Client for calling LLMs with resilience, backoff, and fallback handling.
    """
    
    BACKOFF_STEPS = [5, 10, 20, 40, 60]
    MAX_VALIDATION_RETRIES = 3
    MAX_EMPTY_RETRIES = 3
    
    def __init__(self, fallback_chain: List[str] = None):
        self.fallback_chain = fallback_chain or DEFAULT_FALLBACK_CHAIN
        self.log = logger.getChild("ResilientLLMClient")
        
        # Ensure resilience persistence directory exists
        self.persist_dir = os.path.join(os.getcwd(), "logs", "resilience")
        os.makedirs(self.persist_dir, exist_ok=True)
        
    def _save_state(self, run_id: str, attempt: int, model: str, error: str, kwargs: Dict[str, Any]):
        """Persist state of a failed request to allow later recovery/debugging"""
        state_file = os.path.join(self.persist_dir, f"state_{run_id}.json")
        state_data = {
            "timestamp": time.time(),
            "attempt": attempt,
            "model": model,
            "error": error,
            "kwargs": {k: v for k, v in kwargs.items() if k != "api_key"} # exclude sensitive data
        }
        try:
            with open(state_file, "w", encoding="utf-8") as f:
                json.dump(state_data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.log.error(f"Failed to persist state for run {run_id}: {str(e)}")

    def _cleanup_state(self, run_id: str):
        """Remove state file after successful completion"""
        state_file = os.path.join(self.persist_dir, f"state_{run_id}.json")
        if os.path.exists(state_file):
            try:
                os.remove(state_file)
            except Exception:
                pass

    def _is_json_expected(self, kwargs: Dict[str, Any]) -> bool:
        """Check if JSON output is explicitly expected."""
        # Check explicit format
        if kwargs.get("response_format") == {"type": "json_object"}:
            return True
            
        # Check system prompt heuristically
        messages = kwargs.get("messages", [])
        if messages and len(messages) > 0 and messages[0].get("role") == "system":
            system_prompt = messages[0].get("content", "").lower()
            if "json" in system_prompt:
                return True
                
        return False

    def _fix_simple_json_errors(self, content: str) -> str:
        """Attempt to fix common simple JSON formatting errors."""
        content = content.strip()
        # Remove markdown code blocks if present
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
            
        if content.endswith("```"):
            content = content[:-3]
            
        content = content.strip()
        return content

    def _setup_api_key_for_model(self, model: str, kwargs: Dict[str, Any]):
        """Inject appropriate API key and base URL based on the model provider."""
        if "maritaca" in model:
            pure_model_name = model.split("/")[-1]
            kwargs["model"] = f"openai/{pure_model_name}"
            kwargs["api_base"] = "https://chat.maritaca.ai/api"
            kwargs["api_key"] = env_manager.get("MARITACA_API_KEY")
        elif "groq" in model:
            kwargs["api_key"] = env_manager.get("GROQ_API_KEY")
        elif "gemini" in model:
            kwargs["api_key"] = env_manager.get("GEMINI_API_KEY")
        elif "openai" in model:
            kwargs["api_key"] = env_manager.get("OPENAI_API_KEY")
        elif "anthropic" in model:
            kwargs["api_key"] = env_manager.get("ANTHROPIC_API_KEY")

    async def call_with_resilience(self, **kwargs) -> litellm.ModelResponse:
        """
        Executes a litellm acompletion call with robust resilience.
        Handles RateLimits, Timeouts, Provider Overload, Empty Responses,
        JSON validation, and performs automatic fallback if the main model fails continuously.
        """
        run_id = str(uuid.uuid4())
        original_model = kwargs.get("model")
        
        # Determine the sequence of models to try
        models_to_try = [original_model] + [m for m in self.fallback_chain if m != original_model]
        
        for model_idx, current_model in enumerate(models_to_try):
            self.log.info(f"[{run_id}] Attempting model: {current_model} (Priority {model_idx + 1})")
            
            # Prepare kwargs for current model
            model_kwargs = kwargs.copy()
            model_kwargs["model"] = current_model
            self._setup_api_key_for_model(current_model, model_kwargs)
            
            # 5 retries per model due to infrastructure errors (RateLimit, Timeout, etc.)
            for attempt, backoff in enumerate(self.BACKOFF_STEPS, 1):
                try:
                    response = await self._execute_and_validate(model_kwargs, run_id)
                    
                    # If we reach here, the call succeeded and response is valid
                    self._cleanup_state(run_id)
                    return response
                    
                except litellm.RateLimitError as e:
                    error_msg = f"Rate Limit on {current_model}. Waiting {backoff}s."
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    await asyncio.sleep(backoff)
                    
                except (litellm.Timeout, litellm.APIConnectionError) as e:
                    error_msg = f"Timeout/Connection Error on {current_model}. Waiting {backoff}s."
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    await asyncio.sleep(backoff)
                    
                except litellm.APIError as e: # Catch 500, 502, 503, etc.
                    error_msg = f"API Error (Overload/Server) on {current_model}. Waiting {backoff}s. Error: {str(e)}"
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    await asyncio.sleep(backoff)
                    
                except ValueError as e:
                    # Non-recoverable infrastructure error for this model? 
                    # E.g. empty response repeatedly or invalid JSON repeatedly.
                    error_msg = f"Validation Error on {current_model}: {str(e)}. Giving up on this model."
                    self.log.error(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    break # Give up on this model, go to next fallback
                    
                except Exception as e:
                    error_msg = f"Unexpected Error on {current_model}: {str(e)}. Waiting {backoff}s."
                    self.log.error(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    await asyncio.sleep(backoff)
                    
            self.log.error(f"[{run_id}] Model {current_model} failed after 5 attempts. Moving to fallback if available.")
            
        # If we exhausted all models
        error_final = f"All models failed for run {run_id}. Original model: {original_model}"
        self.log.critical(error_final)
        raise Exception(error_final)

    async def _execute_and_validate(self, kwargs: Dict[str, Any], run_id: str) -> litellm.ModelResponse:
        """
        Executes acompletion, handles interrupted responses, and validates content.
        Raises ValueError if the content is persistently invalid.
        """
        model = kwargs.get("model")
        messages = kwargs.get("messages", [])
        expect_json = self._is_json_expected(kwargs)
        
        # Validation Loop (Empty / JSON / Interrupted)
        for validation_attempt in range(1, self.MAX_VALIDATION_RETRIES + 1):
            if "timeout" not in kwargs:
                kwargs["timeout"] = 120.0
                
            response = await acompletion(**kwargs)
            
            content = response.choices[0].message.content
            finish_reason = response.choices[0].finish_reason
            
            # 1. Handle Interrupted Responses (length)
            while finish_reason == "length":
                self.log.info(f"[{run_id}] Response interrupted (length). Requesting continuation.")
                # Append the partial response to messages and ask to continue
                messages.append({"role": "assistant", "content": content})
                messages.append({"role": "user", "content": "A sua resposta foi cortada. Por favor, continue exatamente de onde parou."})
                kwargs["messages"] = messages
                
                cont_response = await acompletion(**kwargs)
                cont_content = cont_response.choices[0].message.content
                finish_reason = cont_response.choices[0].finish_reason
                
                content += cont_content
                
                # Update the original response object to reflect full content
                response.choices[0].message.content = content
                response.choices[0].finish_reason = finish_reason

            # 2. Check for empty response
            if not content or not content.strip():
                if validation_attempt >= self.MAX_EMPTY_RETRIES:
                    raise ValueError("Received empty response consistently.")
                self.log.warning(f"[{run_id}] Received empty response. Retrying validation loop.")
                continue # Retry acompletion
                
            # 3. Check for JSON validity if expected
            if expect_json:
                content_fixed = self._fix_simple_json_errors(content)
                try:
                    json.loads(content_fixed)
                    # If valid, replace content with fixed version
                    response.choices[0].message.content = content_fixed
                    return response
                except json.JSONDecodeError as e:
                    if validation_attempt >= self.MAX_VALIDATION_RETRIES:
                        raise ValueError(f"Received invalid JSON consistently. Last error: {str(e)}")
                    
                    self.log.warning(f"[{run_id}] Invalid JSON received. Sending correction prompt.")
                    # Provide feedback to the model
                    correction_msg = f"O JSON retornado é inválido. Erro de sintaxe: {str(e)}. Por favor, corrija e retorne APENAS um JSON válido. Conteúdo anterior: {content}"
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": correction_msg})
                    kwargs["messages"] = messages
                    continue # Retry acompletion

            # Validation passed
            return response
            
        raise ValueError("Validation loop exhausted without success.")

resilient_client = ResilientLLMClient()
