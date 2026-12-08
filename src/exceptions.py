"""
Exceções personalizadas do sistema de benchmarking.
"""


class BenchmarkingException(Exception):
    """Exceção base para erros do sistema"""

    pass


class ValidationError(BenchmarkingException):
    """Erro de validação de entrada"""

    pass


class APIError(BenchmarkingException):
    """Erro ao chamar API de LLM"""

    pass


class ExtractionError(BenchmarkingException):
    """Erro ao extrair texto de PDF"""

    pass


class RenderingError(BenchmarkingException):
    """Erro ao renderizar LaTeX"""

    pass


class DatabaseError(BenchmarkingException):
    """Erro ao acessar banco de dados"""

    pass
