import time
import asyncio
import os
from typing import Any, Dict, List
import mlflow
from litellm import completion_cost
from dotenv import load_dotenv

from src.config import EXPERIMENT_NAME
from src.logger import logger
from src.utils.env_manager import env_manager
from src.services.resilience import resilient_client
from src.services.pos_extracao import limpar_pontos
from src.services.prompt_sistema import (
    definir_tipo_reuniao,
    json_para_tabela,
    montar_prompt,
    parsear_resposta,
)

load_dotenv(override=True)

import litellm
litellm.drop_params = True

class LLMOrchestrator:
    def __init__(self, experiment_name: str = EXPERIMENT_NAME):
        self.experiment_name = experiment_name
        self.log = logger.getChild("LLMOrchestrator")
        self._mlflow_configured = False
        self.log.info("LLMOrchestrator initialized", extra={"experiment": experiment_name})

    def _ensure_mlflow_experiment(self) -> None:
        if not self._mlflow_configured:
            mlflow.set_experiment(self.experiment_name)
            self._mlflow_configured = True

    async def call_llm(self, **kwargs) -> Dict[str, Any]:
        model = kwargs.get("model", "unknown")
        temperature = kwargs.get("temperature", 0.0)
        # Fallback entre modelos diferentes pode mascarar o resultado do modelo
        # selecionado no benchmark. O servidor passa allow_fallback=False.
        allow_fallback = bool(kwargs.pop("allow_fallback", True))
        
        self.log.debug("LLM call initiated", extra={"model": model, "temperature": temperature})
        start_time = time.perf_counter()
        
        try:
            self._ensure_mlflow_experiment()
            with mlflow.start_run(run_name=f"Call-{model}-{int(time.time())}", nested=True):
                mlflow.log_param("model", model)
                mlflow.log_param("temperature", temperature)
                
                if "timeout" not in kwargs:
                    kwargs["timeout"] = 120.0
                
                # Use o cliente resiliente que cuida de retries, rate limits e fallbacks
                response = await resilient_client.call_with_resilience(
                    allow_fallback=allow_fallback,
                    **kwargs
                )
                
                end_time = time.perf_counter()
                latency = end_time - start_time
                
                usage = getattr(response, "usage", None)
                prompt_tokens = getattr(usage, "prompt_tokens", 0) if usage else 0
                completion_tokens = getattr(usage, "completion_tokens", 0) if usage else 0
                total_tokens = getattr(usage, "total_tokens", 0) if usage else 0
                
                try:
                    cost = completion_cost(completion_response=response)
                except Exception:
                    cost = 0.0
                
                mlflow.log_metric("latency", latency)
                mlflow.log_metric("cost", cost)
                mlflow.log_metric("prompt_tokens", prompt_tokens)
                mlflow.log_metric("completion_tokens", completion_tokens)
                mlflow.log_metric("total_tokens", total_tokens)
                
                return {
                    "status": "success",
                    "content": response.choices[0].message.content,
                    "latency": latency,
                    "cost": cost,
                    "usage": {
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                        "total_tokens": total_tokens
                    },
                    "raw_response": response
                }
        except Exception as e:
            end_time = time.perf_counter()
            return {
                "status": "error",
                "error": str(e),
                "latency": end_time - start_time
            }

    async def generate_stochastic_samples(self, n: int = 3, **kwargs) -> List[str]:
        temp = kwargs.get("temperature", 0.8)
        kwargs["temperature"] = temp
        
        tasks = [self.call_llm(**kwargs) for _ in range(n)]
        results = await asyncio.gather(*tasks)
        
        samples = []
        for res in results:
            if res["status"] == "success":
                samples.append(res["content"])
        return samples

    async def processar_ata(
        self,
        texto_ata: str,
        model: str,
        allow_fallback: bool = False
    ) -> Dict[str, Any]:
        # Mesmo prompt e mesma forma de envio do sistema de atas: uma única
        # mensagem, temperatura 0, saída em JSON e sem reenvio para corrigir o JSON.
        kwargs = {
            "model": model,
            "messages": [{"role": "user", "content": montar_prompt(texto_ata)}],
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "validar_json": False,
            "allow_fallback": allow_fallback
        }

        resposta = await self.call_llm(**kwargs)
        if resposta.get("status") != "success":
            return resposta

        bruto = resposta.get("content") or ""
        resposta["raw_content"] = bruto
        try:
            # Mesma limpeza que o sistema aplica antes de salvar os pontos.
            dados = limpar_pontos(parsear_resposta(bruto))
            definir_tipo_reuniao(dados, texto_ata)
            resposta["content"] = json_para_tabela(dados)
        except (ValueError, TypeError) as error:
            # O sistema também rejeita a ata quando não consegue ler o JSON.
            return {
                "status": "error",
                "error": f"Resposta não é um JSON válido: {error}",
                "latency": resposta.get("latency", 0.0),
                "raw_content": bruto,
            }
        return resposta

orchestrator = LLMOrchestrator()
