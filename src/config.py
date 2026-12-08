from typing import List, Dict

DEFAULT_MODELS: List[str] = [
    "groq/openai/gpt-oss-120b",
    "groq/qwen/qwen3.8-27b",
    "gemini/gemini-3.5-flash-lite",
]

DEFAULT_FALLBACK_CHAIN: List[str] = [
    "gemini/gemini-3.5-flash-lite",
    "openai/gpt-4o",
    "groq/qwen/qwen3.8-27b",
]

EXPERIMENT_NAME = "LLM_Benchmarking_M1"
