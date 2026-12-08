import os
import re
import sys
import time
import hashlib
import json
import shutil
import uuid
import asyncio
import gc
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from litellm import acompletion
import httpx
import pandas as pd

# Adicionar raiz do projeto ao path
project_root = Path(__file__).parent.resolve()
sys.path.insert(0, str(project_root))

from src.logger import logger
from src.utils.env_manager import env_manager
from src.utils.validators import InputValidator
from src.orchestrator import orchestrator
from src.ingestion import ingestor
from src.evaluator import evaluator
from src.validator import validator
from src.renderer import renderer
from src.services.exporter import (
    parse_markdown_table,
    escape_latex,
    gerar_latex_responses,
    gerar_excel_bytes,
)

log = logger.getChild("fastapi_server")

# Carregar variáveis de ambiente
env_manager.load()

app = FastAPI(
    title="LLM Benchmarking Pro API",
    description="Servidor de benchmarking de modelos de linguagem para extração de ATAs",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TEMP_DIR = project_root / "temp"
TEMP_DIR.mkdir(exist_ok=True)
# Respostas brutas e texto de OCR de cada execução (pasta ignorada pelo git).
RESPOSTAS_DIR = project_root / "output" / "respostas"
OCR_ENGINE_ORDER = ("tesseract", "paddle")
OCR_ENGINE_LABELS = {"tesseract": "Tesseract", "paddle": "PaddleOCR"}
NVIDIA_NIM_API_BASE = "https://integrate.api.nvidia.com/v1"
NVIDIA_NIM_MODEL_CACHE_TTL = 60
NVIDIA_NIM_MODEL_CACHE: Dict[str, Tuple[float, List[str]]] = {}

# Jobs de benchmark em memória. O servidor roda com um único worker, então
# isso é suficiente para acompanhar o progresso em tempo real.
JOBS: Dict[str, Dict[str, Any]] = {}
JOB_TTL_SECONDS = 3600
PER_MODEL_TIMEOUT = float(os.getenv("BENCHMARK_MODEL_TIMEOUT", "240"))

KEY_MAP = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "maritaca": "MARITACA_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "nvidia_nim": "NVIDIA_NIM_API_KEY",
}


def _get_key_for_model(model: str) -> Optional[str]:
    provider = model.split("/")[0].lower()
    key_name = KEY_MAP.get(provider, f"{provider.upper()}_API_KEY")
    key = env_manager.get(key_name)
    if not key:
        return None
    key = str(key).strip()
    if not key or key.startswith("your_"):
        return None
    return key


def _friendly_error(error: str) -> str:
    """Traduz erros técnicos das APIs em mensagens acionáveis para o usuário."""
    text = error or ""
    lower = text.lower()

    # Não use substrings numéricas soltas (ex.: "401"/"403" dentro de
    # contagens de tokens). Só reconheça códigos HTTP em contextos explícitos.
    auth_patterns = [
        r"invalid\s+api\s+key",
        r"api\s+key\s+not\s+valid",
        r"incorrect\s+api\s+key",
        r"invalid_api_key",
        r"invalid\s+x-api-key",
        r"authentication",
        r"permission\s*denied",
        r"unauthorized",
        r"forbidden",
        r"error\s+code:\s*(401|403)\b",
        r'"code"\s*:\s*(401|403)\b',
        r"\bhttp\s*(401|403)\b",
        r"\bstatus(?:\s+code)?\s*:?\s*(401|403)\b",
        r"\b(401|403)\s+(unauthorized|forbidden)\b",
    ]
    if any(re.search(pattern, lower) for pattern in auth_patterns):
        return (
            "Chave de API inválida ou não autorizada. "
            "Verifique a chave em 'Configurar APIs' e tente novamente."
        )

    # Vem como RateLimitError, mas esperar não resolve: o pedido sozinho passa do limite.
    if "request too large" in lower:
        limite = re.search(r"limit\s+(\d+),\s*requested\s+(\d+)", lower)
        detalhe = (
            f" (limite {limite.group(1)}, pedido {limite.group(2)} tokens)" if limite else ""
        )
        return (
            "A ata é grande demais para o limite de tokens por minuto do plano "
            f"deste provedor{detalhe}. Tentar de novo não resolve; use outro modelo "
            "ou um plano com limite maior."
        )

    if any(term in lower for term in [
        "rate limit", "ratelimit", "too many requests", "quota exceeded",
        "resource_exhausted", "429",
    ]):
        return "Limite de requisições/cota atingido. Aguarde alguns instantes e tente novamente."

    if any(term in lower for term in ["timeout", "timed out", "tempo limite"]):
        return "Tempo limite excedido ao consultar o modelo. Tente novamente."

    if any(term in lower for term in ["not found", "does not exist", "404", "model_not_found"]):
        return "Modelo não encontrado ou indisponível no provedor."

    if any(term in lower for term in ["503", "serviceunavailable", "high demand", "overloaded", "temporary"]):
        return "Serviço temporariamente indisponível (alta demanda). Tente novamente em alguns segundos."

    return (text or "Erro desconhecido")[:500]


def _cleanup_old_jobs():
    now = time.time()
    for job_id, job in list(JOBS.items()):
        finished = job.get("finished_at")
        if finished and now - finished > JOB_TTL_SECONDS:
            JOBS.pop(job_id, None)


def _remove_staging_dir(staging_dir: Path, job_id: str) -> None:
    if not staging_dir.exists():
        return
    try:
        shutil.rmtree(staging_dir)
    except OSError as error:
        log.error(
            "Não foi possível remover arquivos temporários do lote",
            extra={"job_id": job_id, "directory": str(staging_dir), "error": str(error)},
        )


def _remove_staged_file(temp_path: Path, job_id: str) -> None:
    try:
        temp_path.unlink(missing_ok=True)
    except OSError as error:
        log.error(
            "Não foi possível remover o PDF temporário do par",
            extra={"job_id": job_id, "file": str(temp_path), "error": str(error)},
        )


def _job_update(job_id: str, percent: Optional[int] = None, detail: Optional[str] = None, **fields):
    job = JOBS.get(job_id)
    if not job:
        return
    if percent is not None:
        job["percent"] = max(0, min(100, int(percent)))
    if detail is not None:
        job["detail"] = detail
    job.update(fields)


def _failure_result(model: str, message: str, elapsed: float = 0.0) -> Dict[str, Any]:
    return {
        "Modelo": model,
        "Provedor": model.split("/")[0].upper(),
        "Score Geral (%)": 0,
        "Campos Exatos (%)": 0,
        "Token F1 (%)": 0,
        "Levenshtein Sim (%)": 0,
        "Levenshtein Bruto (%)": 0,
        "Cosseno Sim": 0,
        "Custo (USD)": 0,
        "Latência (s)": round(elapsed, 2),
        "LaTeX Válido": "N/A",
        "Idêntico": "N/A",
        "Resultado": f"Falha na execução: {message}",
        "Status": "Falha"
    }


def _salvar_artefato(job_id: str, nome: str, conteudo: str) -> str:
    """Grava um artefato da execução e retorna o caminho relativo ao projeto.

    Uma falha ao gravar não deve interromper o benchmark: é registrada no log e
    o retorno fica vazio.
    """
    nome_seguro = re.sub(r"[^\w.\-]+", "_", nome)
    destino = RESPOSTAS_DIR / job_id / nome_seguro
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8")
        return str(destino.relative_to(project_root))
    except OSError as error:
        log.warning(
            "Não foi possível salvar o artefato da execução",
            extra={"job_id": job_id, "file": nome_seguro, "error": str(error)},
        )
        return ""


def _evaluate_response(content: str, gabarito: str) -> Dict[str, Any]:
    """Calcula métricas e valida o LaTeX. Executado fora do event loop."""
    metrics = evaluator.run_suite(content, gabarito)

    latex_status = "Não"
    try:
        ctx = {
            "titulo": "TCC Benchmarking",
            "data": "2026",
            "participantes": ["LLM"],
            "decisoes": content
        }
        tex = renderer.render("ata_template.tex", ctx)
        val = validator.check_integrity(tex)
        latex_status = "Sim" if val.get("status") == "Success" else "Não"
    except Exception as e:
        # Uma falha na validação LaTeX não deve descartar as métricas já calculadas.
        log.error(f"Erro na validação LaTeX: {e}")

    return {
        "metrics": metrics,
        "latex_status": latex_status
    }


async def _extract_text_without_abandoning_worker(
    temp_path: Path, ocr_engine: str, allow_fallback: bool = True
) -> str:
    extraction_task = asyncio.create_task(
        asyncio.to_thread(
            ingestor.extract_text, str(temp_path), ocr_engine, allow_fallback
        )
    )
    try:
        return await asyncio.shield(extraction_task)
    except asyncio.CancelledError:
        try:
            await extraction_task
        except Exception as error:
            log.error(
                "A extração em andamento falhou durante o cancelamento",
                extra={"file": temp_path.name, "error": str(error)},
            )
        raise


async def _run_benchmark_job(
    job_id: str,
    pairs: List[Tuple[Path, str, str]],
    selected_models: List[str],
    ocr_engines: List[str],
):
    job = JOBS[job_id]
    job["status"] = "running"
    results: List[Dict[str, Any]] = []

    try:
        pair_count = len(pairs)
        log.info(
            "Iniciando lote sequencial",
            extra={
                "job_id": job_id,
                "pairs": pair_count,
                "ocr_engines": ocr_engines,
            },
        )
        for pair_index, (temp_path, gabarito, filename) in enumerate(pairs, start=1):
            pair_start = (pair_index - 1) * 100 / pair_count
            pair_end = pair_index * 100 / pair_count
            log.info(
                "Iniciando processamento do par",
                extra={
                    "job_id": job_id,
                    "pair": pair_index,
                    "pairs": pair_count,
                    "file": filename,
                },
            )
            engine_count = len(ocr_engines)
            for engine_index, ocr_engine in enumerate(ocr_engines, start=1):
                motor = OCR_ENGINE_LABELS[ocr_engine]
                step_start = pair_start + (engine_index - 1) * (pair_end - pair_start) / engine_count
                step_end = pair_start + engine_index * (pair_end - pair_start) / engine_count
                try:
                    _job_update(
                        job_id,
                        int(step_start),
                        f"Par {pair_index}/{pair_count} ({motor}): extraindo texto de {filename}...",
                    )
                    text_ata = await _extract_text_without_abandoning_worker(
                        temp_path, ocr_engine, allow_fallback=engine_count == 1
                    )
                    if not text_ata or not text_ata.strip():
                        raise RuntimeError("Nenhum texto foi extraído do PDF.")
                    prefixo_par = f"{pair_index:02d}_{Path(filename).stem}"
                    _salvar_artefato(
                        job_id, f"{prefixo_par}__texto_{ocr_engine}.txt", text_ata
                    )
                    log.info(
                        "Extração concluída para o par",
                        extra={
                            "job_id": job_id,
                            "pair": pair_index,
                            "file": filename,
                            "characters": len(text_ata),
                        },
                    )
                except asyncio.CancelledError:
                    raise
                except Exception as error:
                    log.exception(
                        "Falha isolada no arquivo; lote continuará",
                        extra={
                            "job_id": job_id,
                            "pair": pair_index,
                            "file": filename,
                            "error": str(error),
                        },
                    )
                    error_message = _friendly_error(str(error))
                    for model in selected_models:
                        failed = _failure_result(
                            model,
                            f"Falha ao processar {filename}: {error_message}",
                        )
                        failed["Arquivo"] = filename
                        failed["OCR"] = motor
                        results.append(failed)
                    _job_update(
                        job_id,
                        int(step_end),
                        f"Par {pair_index}/{pair_count} ({motor}): erro em {filename}; "
                        "seguindo com o lote.",
                        results=list(results),
                    )
                    gc.collect()
                    continue

                model_count = len(selected_models)
                for model_index, model in enumerate(selected_models, start=1):
                    model_percent = step_start + (0.1 + 0.9 * model_index / model_count) * (
                        step_end - step_start
                    )
                    _job_update(
                        job_id,
                        int(model_percent),
                        f"Par {pair_index}/{pair_count} ({motor}) — modelo {model_index}/{model_count}: "
                        f"{model} consultando para {filename}...",
                    )

                    if not _get_key_for_model(model):
                        message = (
                            f"Chave de API não configurada para o provedor "
                            f"{model.split('/')[0].upper()}. Clique em 'Configurar APIs'."
                        )
                        log.warning(
                            "Modelo ignorado por falta de chave de API",
                            extra={
                                "job_id": job_id,
                                "pair": pair_index,
                                "file": filename,
                                "model": model,
                            },
                        )
                        failed = _failure_result(model, message)
                        failed["Arquivo"] = filename
                        failed["OCR"] = motor
                        results.append(failed)
                        job["results"] = list(results)
                        continue

                    start_t = time.time()
                    try:
                        response = await asyncio.wait_for(
                            orchestrator.processar_ata(
                                text_ata, model, allow_fallback=False
                            ),
                            timeout=PER_MODEL_TIMEOUT,
                        )
                    except asyncio.TimeoutError:
                        response = {
                            "status": "error",
                            "error": f"Tempo limite de {PER_MODEL_TIMEOUT:.0f}s excedido.",
                        }
                    except asyncio.CancelledError:
                        raise
                    except Exception as error:
                        response = {"status": "error", "error": str(error)}

                    elapsed = time.time() - start_t
                    if response.get("status") == "success":
                        content = response.get("content") or ""
                        # JSON devolvido pelo modelo e a tabela derivada dele.
                        resposta_bruta = _salvar_artefato(
                            job_id,
                            f"{prefixo_par}__{ocr_engine}__{model}.json",
                            response.get("raw_content") or content,
                        )
                        _salvar_artefato(
                            job_id, f"{prefixo_par}__{ocr_engine}__{model}.md", content
                        )
                        try:
                            evaluation = await asyncio.to_thread(
                                _evaluate_response, content, gabarito
                            )
                            metrics = evaluation["metrics"]
                            latex_status = evaluation["latex_status"]
                        except asyncio.CancelledError:
                            raise
                        except Exception as error:
                            log.exception(
                                "Erro ao calcular métricas",
                                extra={
                                    "job_id": job_id,
                                    "pair": pair_index,
                                    "file": filename,
                                    "model": model,
                                    "error": str(error),
                                },
                            )
                            metrics = {}
                            latex_status = "Não"

                        campos_exatos = metrics.get("campos_exatos_sim")
                        results.append({
                            "Arquivo": filename,
                            "OCR": motor,
                            "Modelo": model,
                            "Provedor": model.split("/")[0].upper(),
                            "Score Geral (%)": round(
                                metrics.get("score_geral", 0), 2
                            ),
                            "Campos Exatos (%)": (
                                round(campos_exatos, 2)
                                if campos_exatos is not None
                                else None
                            ),
                            "Token F1 (%)": round(
                                metrics.get("token_f1", 0), 2
                            ),
                            "Levenshtein Sim (%)": round(
                                metrics.get("levenshtein_sim", 0), 2
                            ),
                            "Levenshtein Bruto (%)": round(
                                metrics.get("levenshtein_sim_bruto", 0), 2
                            ),
                            "Cosseno Sim": round(metrics.get("cosine_sim", 0), 3),
                            "Custo (USD)": round(response.get("cost", 0.0), 6),
                            "Latência (s)": round(elapsed, 2),
                            "LaTeX Válido": latex_status,
                            "Idêntico": (
                                "Sim" if metrics.get("is_identical", False) else "Não"
                            ),
                            "Resultado": content,
                            "Resposta Bruta": resposta_bruta,
                            "Status": "Sucesso",
                        })
                    else:
                        if response.get("raw_content"):
                            # Ex.: JSON inválido: guarda o que o modelo devolveu.
                            _salvar_artefato(
                                job_id,
                                f"{prefixo_par}__{ocr_engine}__{model}__invalida.txt",
                                response["raw_content"],
                            )
                        error_message = _friendly_error(
                            response.get("error", "Erro na execução do modelo")
                        )
                        log.error(
                            "Falha na execução do modelo para o par",
                            extra={
                                "job_id": job_id,
                                "pair": pair_index,
                                "file": filename,
                                "model": model,
                                "error": error_message,
                            },
                        )
                        failed = _failure_result(model, error_message, elapsed)
                        failed["Arquivo"] = filename
                        failed["OCR"] = motor
                        results.append(failed)

                    log.info(
                        "Modelo concluído para o par",
                        extra={
                            "job_id": job_id,
                            "pair": pair_index,
                            "file": filename,
                            "model": model,
                            "status": results[-1]["Status"],
                            "elapsed_seconds": elapsed,
                        },
                    )
                    job["results"] = list(results)
                    del response
                text_ata = None

            log.info(
                "Par concluído; liberando recursos temporários",
                extra={"job_id": job_id, "pair": pair_index, "file": filename},
            )
            _remove_staged_file(temp_path, job_id)
            gc.collect()

        success_count = sum(1 for r in results if r["Status"] == "Sucesso")
        _job_update(
            job_id,
            100,
            f"Lote concluído: {success_count}/{len(results)} execuções com sucesso "
            f"em {pair_count} arquivo(s).",
            status="completed",
            results=results
        )

    except asyncio.CancelledError:
        _job_update(
            job_id,
            job.get("percent", 0),
            "Benchmark cancelado pelo usuário.",
            status="cancelled",
            results=results
        )
        raise
    except Exception as e:
        log.exception("Benchmark job failed")
        message = _friendly_error(str(e))
        _job_update(
            job_id,
            job.get("percent", 0),
            f"Erro: {message}",
            status="failed",
            error=message,
            results=results
        )
    finally:
        staging_dir = pairs[0][0].parent if pairs else None
        if staging_dir and staging_dir.exists():
            _remove_staging_dir(staging_dir, job_id)
        job["finished_at"] = time.time()


@app.get("/")
async def get_index():
    index_file = project_root / "web" / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Arquivo web/index.html não encontrado.")
    return FileResponse(str(index_file))


@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)


def _public_key(name: str) -> str:
    """Retorna a chave apenas se for utilizável (não retorna placeholders)."""
    value = (env_manager.get(name) or "").strip()
    if not value or value.startswith("your_"):
        return ""
    return value


def _parse_nvidia_models(payload: Any) -> List[str]:
    """Converte a resposta OpenAI-compatible da NVIDIA em nomes LiteLLM."""
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        return []
    return sorted(
        {
            f"nvidia_nim/{item['id'].strip()}"
            for item in data
            if isinstance(item, dict)
            and isinstance(item.get("id"), str)
            and item["id"].strip()
        }
    )


async def _discover_nvidia_models(api_key: str) -> Tuple[List[str], Optional[str]]:
    cache_key = hashlib.sha256(api_key.encode("utf-8")).hexdigest()
    cached = NVIDIA_NIM_MODEL_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < NVIDIA_NIM_MODEL_CACHE_TTL:
        return list(cached[1]), None

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{NVIDIA_NIM_API_BASE}/models",
                headers={"Authorization": f"Bearer {api_key}"},
            )
    except httpx.RequestError as error:
        log.warning(
            "Falha de conexão ao consultar modelos NVIDIA NIM",
            extra={"error_type": type(error).__name__},
        )
        return [], "Não foi possível conectar à API da NVIDIA NIM."

    if response.status_code in (401, 403):
        return [], "A NVIDIA NIM recusou a chave. Verifique a API key do NVIDIA NIM."
    if response.status_code == 429:
        return [], "Limite de consultas da NVIDIA NIM atingido; tente novamente em instantes."
    if response.status_code >= 400:
        log.warning(
            "NVIDIA NIM não conseguiu listar modelos",
            extra={"status_code": response.status_code},
        )
        return [], f"A NVIDIA NIM retornou HTTP {response.status_code} ao listar modelos."

    try:
        models = _parse_nvidia_models(response.json())
    except ValueError:
        log.warning("NVIDIA NIM retornou JSON inválido ao listar modelos")
        return [], "A NVIDIA NIM retornou uma resposta inválida ao listar modelos."

    if not models:
        return [], "Nenhum modelo disponível foi retornado para essa chave NVIDIA NIM."

    NVIDIA_NIM_MODEL_CACHE[cache_key] = (time.time(), models)
    return models, None


@app.get("/api/config")
async def get_config():
    apis_configured = env_manager.get_configured_apis()
    configured_count = sum(1 for v in apis_configured.values() if v)
    available_models = InputValidator.models_for_configured_apis(apis_configured)
    model_discovery_errors = {}
    nvidia_key = _public_key("NVIDIA_NIM_API_KEY")
    if nvidia_key:
        nvidia_models, discovery_error = await _discover_nvidia_models(nvidia_key)
        available_models.extend(nvidia_models)
        if discovery_error:
            model_discovery_errors["nvidia_nim"] = discovery_error

    return {
        "status": "online",
        "configured_count": configured_count,
        "available_models": available_models,
        "model_discovery_errors": model_discovery_errors,
        "keys": {
            "GEMINI_API_KEY": _public_key("GEMINI_API_KEY"),
            "GROQ_API_KEY": _public_key("GROQ_API_KEY"),
            "OPENAI_API_KEY": _public_key("OPENAI_API_KEY"),
            "MARITACA_API_KEY": _public_key("MARITACA_API_KEY"),
            "NVIDIA_NIM_API_KEY": nvidia_key,
        }
    }


@app.post("/api/config")
async def update_config(payload: Dict[str, str]):
    updated = []
    for key, val in payload.items():
        if key in [
            "GEMINI_API_KEY",
            "GROQ_API_KEY",
            "OPENAI_API_KEY",
            "MARITACA_API_KEY",
            "NVIDIA_NIM_API_KEY",
        ]:
            # persist=True grava no .env para as chaves sobreviverem ao restart.
            if env_manager.set(key, val, persist=True):
                updated.append(key)
    return {"message": "Configurações atualizadas com sucesso.", "updated": updated}


TEST_MODELS = {
    "GEMINI_API_KEY": "gemini/gemini-3.5-flash-lite",
    "GROQ_API_KEY": "groq/qwen/qwen3.8-27b",
    "OPENAI_API_KEY": "openai/gpt-4o-mini",
    "MARITACA_API_KEY": "maritaca/sabia-3",
    "NVIDIA_NIM_API_KEY": "nvidia_nim",
}


async def _test_key(key_name: str, model: str) -> Dict[str, Any]:
    key = _public_key(key_name)
    if not key:
        return {"configured": False, "valid": False, "message": "Não configurada"}

    if key_name == "NVIDIA_NIM_API_KEY":
        models, error = await _discover_nvidia_models(key)
        if error:
            return {"configured": True, "valid": False, "message": error}
        return {
            "configured": True,
            "valid": True,
            "message": f"Chave válida; {len(models)} modelos encontrados.",
        }

    provider = model.split("/")[0]
    kwargs: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": "Responda apenas OK."}],
        "max_tokens": 5,
        "temperature": 0,
        "timeout": 20,
        "num_retries": 0,
        "api_key": key,
    }
    if provider == "maritaca":
        kwargs["model"] = f"openai/{model.split('/')[-1]}"
        kwargs["api_base"] = "https://chat.maritaca.ai/api"

    try:
        await asyncio.wait_for(acompletion(**kwargs), timeout=25)
        return {"configured": True, "valid": True, "message": "Chave válida"}
    except asyncio.TimeoutError:
        return {
            "configured": True,
            "valid": False,
            "message": "Tempo limite excedido ao testar a chave."
        }
    except Exception as e:
        return {
            "configured": True,
            "valid": False,
            "message": _friendly_error(str(e))
        }


@app.post("/api/config/test")
async def test_config():
    names = list(TEST_MODELS.keys())
    outcomes = await asyncio.gather(
        *[_test_key(name, TEST_MODELS[name]) for name in names]
    )
    return {"results": dict(zip(names, outcomes))}


@app.get("/api/benchmark/active")
async def get_active_benchmark():
    for job_id, job in JOBS.items():
        if job.get("status") in ("queued", "running"):
            return {
                "job_id": job_id,
                "status": job.get("status"),
                "percent": job.get("percent", 0),
                "detail": job.get("detail", ""),
            }
    return {"job_id": None}


@app.post("/api/benchmark", status_code=202)
async def run_benchmark(
    files: Optional[List[UploadFile]] = File(None),
    gabaritos: Optional[List[str]] = Form(None),
    models: str = Form(...),
    ocr_engine: str = Form("both"),
    file: Optional[UploadFile] = File(None),
    gabarito: Optional[str] = Form(None),
):
    if ocr_engine not in ("both", *OCR_ENGINE_LABELS):
        raise HTTPException(
            status_code=400,
            detail="Motor de OCR inválido. Use 'both', 'paddle' ou 'tesseract'.",
        )
    # Por padrão cada ata passa pelos dois motores, para compará-los no mesmo lote.
    ocr_engines = list(OCR_ENGINE_ORDER) if ocr_engine == "both" else [ocr_engine]

    upload_files = files or ([file] if file else [])
    answer_keys = gabaritos if gabaritos is not None else ([gabarito] if gabarito else [])
    if not upload_files:
        raise HTTPException(status_code=400, detail="Envie pelo menos um arquivo PDF.")
    if len(upload_files) != len(answer_keys):
        raise HTTPException(
            status_code=400,
            detail="Envie exatamente um gabarito para cada PDF, na mesma ordem.",
        )

    safe_names = []
    for index, (uploaded_file, answer_key) in enumerate(
        zip(upload_files, answer_keys), start=1
    ):
        if not uploaded_file.filename or not uploaded_file.filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400,
                detail=f"O arquivo {index} enviado precisa ser um PDF.",
            )
        valid, message = InputValidator.validate_gabarito(answer_key)
        if not valid:
            raise HTTPException(
                status_code=400,
                detail=f"Gabarito do arquivo {index}: {message}",
            )
        safe_names.append(Path(uploaded_file.filename.replace("\\", "/")).name)

    try:
        selected_models = json.loads(models)
        if not isinstance(selected_models, list) or len(selected_models) == 0:
            raise ValueError()
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Formato de modelos inválido. Envie uma lista JSON de modelos.",
        )

    allowed_models = InputValidator.models_for_configured_apis(
        env_manager.get_configured_apis()
    )
    if any(
        isinstance(model, str) and model.startswith("nvidia_nim/")
        for model in selected_models
    ):
        nvidia_key = _get_key_for_model("nvidia_nim/model")
        if not nvidia_key:
            raise HTTPException(
                status_code=400,
                detail="Configure a chave NVIDIA NIM antes de selecionar seus modelos.",
            )
        nvidia_models, discovery_error = await _discover_nvidia_models(nvidia_key)
        if discovery_error:
            raise HTTPException(status_code=400, detail=discovery_error)
        allowed_models.extend(nvidia_models)

    valid, message = InputValidator.validate_models(
        selected_models, allowed_models=allowed_models
    )
    if not valid:
        raise HTTPException(status_code=400, detail=message)

    # Evita execuções concorrentes (e concorrência no MLflow / arquivos temp).
    active = await get_active_benchmark()
    if active.get("job_id"):
        raise HTTPException(
            status_code=409,
            detail=(
                "Já existe um benchmark em execução. "
                "Aguarde a conclusão ou cancele a execução atual."
            )
        )

    # Se nenhum modelo selecionado tem chave, falha antes de iniciar o job.
    if not any(_get_key_for_model(model) for model in selected_models):
        raise HTTPException(
            status_code=400,
            detail=(
                "Nenhuma chave de API está configurada para os modelos selecionados. "
                "Clique em 'Configurar APIs' e salve suas chaves."
            )
        )

    job_id = str(uuid.uuid4())
    staging_dir = TEMP_DIR / job_id
    pairs: List[Tuple[Path, str, str]] = []
    try:
        staging_dir.mkdir()
        for index, (uploaded_file, answer_key, safe_name) in enumerate(
            zip(upload_files, answer_keys, safe_names), start=1
        ):
            temp_path = staging_dir / f"pair_{index}.pdf"
            size_bytes = 0
            with temp_path.open("wb") as output:
                while True:
                    chunk = await uploaded_file.read(1024 * 1024)
                    if not chunk:
                        break
                    size_bytes += len(chunk)
                    if size_bytes > InputValidator.MAX_FILE_SIZE_MB * 1024 * 1024:
                        raise HTTPException(
                            status_code=413,
                            detail=(
                                f"Arquivo {safe_name} excede o limite de "
                                f"{InputValidator.MAX_FILE_SIZE_MB}MB."
                            ),
                        )
                    output.write(chunk)
            if size_bytes == 0:
                raise HTTPException(
                    status_code=400, detail=f"O arquivo {safe_name} está vazio."
                )
            pairs.append((temp_path, answer_key, safe_name))
            log.info(
                "PDF recebido para processamento",
                extra={
                    "job_id": job_id,
                    "pair": index,
                    "pairs": len(upload_files),
                    "file": safe_name,
                    "size_bytes": size_bytes,
                },
            )
    except HTTPException:
        _remove_staging_dir(staging_dir, job_id)
        raise
    except Exception as error:
        log.exception(
            "Falha ao armazenar arquivos do lote",
            extra={"job_id": job_id, "error": str(error)},
        )
        _remove_staging_dir(staging_dir, job_id)
        raise HTTPException(
            status_code=500, detail=f"Erro ao salvar os PDFs: {str(error)}"
        ) from error
    finally:
        for uploaded_file in upload_files:
            await uploaded_file.close()

    _cleanup_old_jobs()

    JOBS[job_id] = {
        "status": "queued",
        "percent": 0,
        "detail": "Benchmark na fila...",
        "results": [],
        "error": None,
        "created_at": time.time(),
        "finished_at": None,
    }

    log.info(
        "Lote recebido e enfileirado",
        extra={"job_id": job_id, "pairs": len(pairs), "models": len(selected_models)},
    )

    task = asyncio.create_task(
        _run_benchmark_job(job_id, pairs, selected_models, ocr_engines)
    )
    JOBS[job_id]["task"] = task

    return {"job_id": job_id, "status": "queued"}


@app.get("/api/benchmark/{job_id}")
async def get_benchmark_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Execução de benchmark não encontrada.")

    return {
        "job_id": job_id,
        "status": job.get("status", "unknown"),
        "percent": job.get("percent", 0),
        "detail": job.get("detail", ""),
        "results": job.get("results", []),
        "error": job.get("error"),
        "elapsed": round(time.time() - job.get("created_at", time.time()), 1),
    }


@app.delete("/api/benchmark/{job_id}")
async def cancel_benchmark(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Execução de benchmark não encontrada.")

    if job.get("status") in ("completed", "failed", "cancelled"):
        return {"job_id": job_id, "status": job.get("status")}

    task = job.get("task")
    if task and not task.done():
        task.cancel()

    _job_update(
        job_id,
        job.get("percent", 0),
        "Benchmark cancelado pelo usuário.",
        status="cancelled",
        finished_at=time.time()
    )
    return {"job_id": job_id, "status": "cancelled"}


@app.post("/api/export/{fmt}")
async def export_results(fmt: str, results: List[Dict[str, Any]]):
    df = pd.DataFrame(results)

    if fmt == "csv":
        csv_data = df.to_csv(index=False, encoding="utf-8-sig")
        return Response(
            content=csv_data,
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=benchmark_resultados.csv"}
        )
    elif fmt == "json":
        json_data = df.to_json(orient="records", indent=2, force_ascii=False)
        return Response(
            content=json_data,
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=benchmark_resultados.json"}
        )
    elif fmt == "latex":
        latex_str = gerar_latex_responses(df)
        return Response(
            content=latex_str,
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=benchmark_resultados.tex"}
        )
    elif fmt == "excel":
        excel_bytes = gerar_excel_bytes(df)
        return Response(
            content=excel_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=benchmark_resultados.xlsx"}
        )
    else:
        raise HTTPException(status_code=400, detail="Formato de exportação não suportado.")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    print(f"Iniciando servidor FastAPI em http://localhost:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
