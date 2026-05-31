from typing import List, Dict

DEFAULT_MODELS: List[str] = [
    "groq/llama-3.3-70b-versatile",
    "groq/llama-3.1-8b-instant",
    "gemini/gemini-2.5-flash",
]

DEFAULT_FALLBACK_CHAIN: List[str] = [
    "gemini/gemini-2.5-pro",
    "anthropic/claude-3-5-sonnet-20240620",
    "openai/gpt-4o",
    "gemini/gemini-1.5-flash"
]

EXPERIMENT_NAME = "LLM_Benchmarking_M1"
