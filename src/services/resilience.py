import asyncio
import time
import json
import os
import uuid
from typing import Any, Dict, List, Optional, Tuple, cast
import litellm
from litellm import acompletion
from src.logger import logger
from src.config import DEFAULT_FALLBACK_CHAIN
from src.utils.env_manager import env_manager

# Configure litellm global settings if necessary
litellm.drop_params = True

# Mapeamento provedor -> variável de ambiente com a chave
PROVIDER_KEY_MAP = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "maritaca": "MARITACA_API_KEY",
    "nvidia_nim": "NVIDIA_NIM_API_KEY",
}


class ResilientLLMClient:
    """
    Client for calling LLMs with resilience, backoff, and fallback handling.

    Importante: erros que não melhoram com retry (chave inválida, modelo
    inexistente, requisição malformada) falham imediatamente. Somente erros
    transitórios (rate limit, timeout, conexão, 5xx) são repetidos.
    """

    # Apenas 4 tentativas para erros transitórios, sem esperar após a última.
    BACKOFF_STEPS = [2, 5, 10, 20]
    MAX_VALIDATION_RETRIES = 3
    MAX_EMPTY_RETRIES = 3
    DEFAULT_TIMEOUT = 120.0

    def __init__(self, fallback_chain: Optional[List[str]] = None):
        self.fallback_chain = fallback_chain or DEFAULT_FALLBACK_CHAIN
        self.log = logger.getChild("ResilientLLMClient")

        # Ensure resilience persistence directory exists
        self.persist_dir = os.path.join(os.getcwd(), "logs", "resilience")
        os.makedirs(self.persist_dir, exist_ok=True)

    def _save_state(
        self, run_id: str, attempt: int, model: str, error: str, kwargs: Dict[str, Any]
    ):
        """Persist state of a failed request to allow later recovery/debugging"""
        state_file = os.path.join(self.persist_dir, f"state_{run_id}.json")
        state_data = {
            "timestamp": time.time(),
            "attempt": attempt,
            "model": model,
            "error": error,
            "kwargs": {k: v for k, v in kwargs.items() if k != "api_key"},  # exclude sensitive data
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

    @staticmethod
    def _provider_from_model(model: str) -> str:
        return (model or "").split("/")[0].lower()

    def _get_provider_key(self, model: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Retorna (provedor, chave) para provedores conhecidos.

        Para provedores desconhecidos retorna (None, None), permitindo que o
        litellm resolva credenciais (endpoints customizados, testes, etc.).
        """
        provider = self._provider_from_model(model)
        key_name = PROVIDER_KEY_MAP.get(provider)
        if not key_name:
            return None, None

        key = env_manager.get(key_name)
        if not key:
            return provider, None

        key = str(key).strip()
        if not key or key.startswith("your_"):
            return provider, None

        return provider, key

    def is_model_configured(self, model: str) -> bool:
        """Indica se o provedor do modelo possui uma chave utilizável."""
        provider, key = self._get_provider_key(model)
        # Provedores desconhecidos são deixados para o litellm resolver.
        return provider is None or key is not None

    def _setup_api_key_for_model(self, model: str, kwargs: Dict[str, Any]):
        """Inject appropriate API key and base URL based on the model provider."""
        provider, key = self._get_provider_key(model)

        if provider is None:
            # Provedor desconhecido: mantém api_key explícita, se houver.
            return

        if not key:
            raise litellm.AuthenticationError(
                message=(
                    f"Chave de API para o modelo '{model}' não está configurada. "
                    "Configure sua chave no painel 'Configurar APIs'."
                ),
                llm_provider=provider,
                model=model,
            )

        if provider == "maritaca":
            pure_model_name = model.split("/")[-1]
            kwargs["model"] = f"openai/{pure_model_name}"
            kwargs["api_base"] = "https://chat.maritaca.ai/api"

        kwargs["api_key"] = key

    def _build_model_sequence(self, original_model: str, allow_fallback: bool) -> List[str]:
        """Monta a fila de modelos, ignorando fallbacks sem chave configurada."""
        models = [original_model]
        if not allow_fallback:
            return models

        for fallback in self.fallback_chain:
            if not fallback or fallback in models:
                continue
            if not self.is_model_configured(fallback):
                self.log.warning(f"Skipping fallback model '{fallback}': API key not configured.")
                continue
            models.append(fallback)

        return models

    async def call_with_resilience(self, **kwargs) -> litellm.ModelResponse:
        """
        Executes a litellm acompletion call with robust resilience.
        Handles RateLimits, Timeouts, Provider Overload, Empty Responses,
        JSON validation, and performs automatic fallback if the main model fails continuously.
        """
        run_id = str(uuid.uuid4())
        original_model = kwargs.get("model")
        if not original_model:
            raise ValueError("O parâmetro 'model' é obrigatório.")

        allow_fallback = bool(kwargs.pop("allow_fallback", True))
        # Falso para reproduzir um cliente sem reenvio de correção de JSON
        # (o sistema de atas recebe a resposta uma única vez).
        validar_json = bool(kwargs.pop("validar_json", True))
        models_to_try = self._build_model_sequence(original_model, allow_fallback)
        last_error: Optional[Exception] = None

        for model_idx, current_model in enumerate(models_to_try):
            is_primary = model_idx == 0
            self.log.info(
                f"[{run_id}] Attempting model: {current_model} "
                f"(Priority {model_idx + 1}/{len(models_to_try)})"
            )

            # Prepare kwargs for current model
            model_kwargs = kwargs.copy()
            model_kwargs["model"] = current_model
            # Copia a lista para não acumular mensagens entre tentativas/modelos.
            model_kwargs["messages"] = list(kwargs.get("messages", []))
            # O litellm não deve fazer retries próprios: nós controlamos isso.
            model_kwargs.setdefault("num_retries", 0)

            try:
                self._setup_api_key_for_model(current_model, model_kwargs)
            except litellm.AuthenticationError as e:
                self._save_state(run_id, 0, current_model, str(e), model_kwargs)
                if is_primary:
                    raise
                last_error = e
                self.log.warning(f"[{run_id}] Skipping fallback '{current_model}': {e}")
                continue

            for attempt, backoff in enumerate(self.BACKOFF_STEPS, 1):
                try:
                    response = await self._execute_and_validate(model_kwargs, run_id, validar_json)

                    # If we reach here, the call succeeded and response is valid
                    self._cleanup_state(run_id)
                    return response

                except (
                    litellm.AuthenticationError,
                    litellm.PermissionDeniedError,
                    litellm.BadRequestError,
                    litellm.NotFoundError,
                    litellm.UnprocessableEntityError,
                ) as e:
                    # Erros que não melhoram com retry. Para o modelo principal,
                    # propaga imediatamente para o usuário ver o problema real.
                    error_msg = f"Erro não recuperável em {current_model}: {str(e)}"
                    self.log.error(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    if is_primary:
                        raise
                    break  # Tenta o próximo fallback, se existir.

                except litellm.RateLimitError as e:
                    error_msg = f"Rate Limit on {current_model}. Waiting {backoff}s."
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    if attempt < len(self.BACKOFF_STEPS):
                        await asyncio.sleep(backoff)

                except litellm.Timeout as e:
                    error_msg = f"Timeout on {current_model}. Waiting {backoff}s."
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    if attempt < len(self.BACKOFF_STEPS):
                        await asyncio.sleep(backoff)

                except litellm.APIConnectionError as e:
                    error_msg = f"Connection Error on {current_model}. Waiting {backoff}s."
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    if attempt < len(self.BACKOFF_STEPS):
                        await asyncio.sleep(backoff)

                except (litellm.InternalServerError, litellm.ServiceUnavailableError) as e:
                    error_msg = (
                        f"API Error (Overload/Server) on {current_model}. "
                        f"Waiting {backoff}s. Error: {str(e)}"
                    )
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    if attempt < len(self.BACKOFF_STEPS):
                        await asyncio.sleep(backoff)

                except litellm.APIError as e:
                    # APIError é a base de vários erros. Erros 4xx (exceto os já
                    # tratados acima) não devem ser repetidos.
                    status_code = getattr(e, "status_code", None)
                    try:
                        status_code = int(status_code) if status_code is not None else None
                    except (TypeError, ValueError):
                        status_code = None

                    if status_code and 400 <= status_code < 500:
                        error_msg = f"API Error {status_code} em {current_model}: {str(e)}"
                        self.log.error(f"[{run_id}] {error_msg}")
                        self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                        last_error = e
                        if is_primary:
                            raise
                        break

                    error_msg = (
                        f"API Error (Overload/Server) on {current_model}. "
                        f"Waiting {backoff}s. Error: {str(e)}"
                    )
                    self.log.warning(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    if attempt < len(self.BACKOFF_STEPS):
                        await asyncio.sleep(backoff)

                except ValueError as e:
                    # Non-recoverable infrastructure error for this model?
                    # E.g. empty response repeatedly or invalid JSON repeatedly.
                    error_msg = (
                        f"Validation Error on {current_model}: {str(e)}. Giving up on this model."
                    )
                    self.log.error(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    break  # Give up on this model, go to next fallback

                except Exception as e:
                    # Erro inesperado: não martela o provedor com retries longos.
                    error_msg = f"Unexpected Error on {current_model}: {str(e)}"
                    self.log.error(f"[{run_id}] {error_msg}")
                    self._save_state(run_id, attempt, current_model, str(e), model_kwargs)
                    last_error = e
                    break

            self.log.error(
                f"[{run_id}] Model {current_model} failed after "
                f"{len(self.BACKOFF_STEPS)} attempts. Moving to fallback if available."
            )

        # If we exhausted all models
        error_final = (
            f"All models failed for run {run_id}. Original model: {original_model}. "
            f"Last error: {last_error}"
        )
        self.log.critical(error_final)
        raise RuntimeError(error_final) from last_error

    async def _execute_and_validate(
        self, kwargs: Dict[str, Any], run_id: str, validar_json: bool = True
    ) -> litellm.ModelResponse:
        """
        Executes acompletion, handles interrupted responses, and validates content.
        Raises ValueError if the content is persistently invalid.
        """
        model = kwargs.get("model")
        messages = list(kwargs.get("messages", []))
        expect_json = validar_json and self._is_json_expected(kwargs)
        timeout = float(kwargs.get("timeout") or self.DEFAULT_TIMEOUT)

        # Validation Loop (Empty / JSON / Interrupted)
        for validation_attempt in range(1, self.MAX_VALIDATION_RETRIES + 1):
            kwargs["messages"] = messages
            kwargs.setdefault("timeout", timeout)

            try:
                response = await asyncio.wait_for(acompletion(**kwargs), timeout=timeout + 10.0)
            except asyncio.TimeoutError as exc:
                raise litellm.Timeout(
                    message=f"Request to {model} timed out after {timeout:.0f}s",
                    llm_provider=self._provider_from_model(str(model or "")),
                    model=model,
                ) from exc

            content = response.choices[0].message.content or ""
            finish_reason = response.choices[0].finish_reason

            # 1. Handle Interrupted Responses (length)
            while finish_reason == "length":
                self.log.info(f"[{run_id}] Response interrupted (length). Requesting continuation.")
                # Append the partial response to messages and ask to continue
                messages.append({"role": "assistant", "content": content})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "A sua resposta foi cortada. Por favor, "
                            "continue exatamente de onde parou."
                        ),
                    }
                )
                kwargs["messages"] = messages

                try:
                    cont_response = await asyncio.wait_for(
                        acompletion(**kwargs), timeout=timeout + 10.0
                    )
                except asyncio.TimeoutError as exc:
                    raise litellm.Timeout(
                        message=f"Continuation request to {model} timed out after {timeout:.0f}s",
                        llm_provider=self._provider_from_model(str(model or "")),
                        model=model,
                    ) from exc

                cont_content = cont_response.choices[0].message.content or ""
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
                continue  # Retry acompletion

            # 3. Check for JSON validity if expected
            if expect_json:
                content_fixed = self._fix_simple_json_errors(content)
                try:
                    json.loads(content_fixed)
                    # If valid, replace content with fixed version
                    response.choices[0].message.content = content_fixed
                    return cast(litellm.ModelResponse, response)
                except json.JSONDecodeError as e:
                    if validation_attempt >= self.MAX_VALIDATION_RETRIES:
                        raise ValueError(
                            f"Received invalid JSON consistently. Last error: {str(e)}"
                        )

                    self.log.warning(
                        f"[{run_id}] Invalid JSON received. Sending correction prompt."
                    )
                    # Provide feedback to the model
                    correction_msg = (
                        f"O JSON retornado é inválido. Erro de sintaxe: {str(e)}. "
                        "Por favor, corrija e retorne APENAS um JSON válido. "
                        f"Conteúdo anterior: {content}"
                    )
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": correction_msg})
                    kwargs["messages"] = messages
                    continue  # Retry acompletion

            # Validation passed
            return cast(litellm.ModelResponse, response)

        raise ValueError("Validation loop exhausted without success.")


resilient_client = ResilientLLMClient()
