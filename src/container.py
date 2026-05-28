"""
Service Container para Injeção de Dependências.
Padrão Singleton para gerenciar instâncias.
"""

from typing import Optional

from src.logger import logger


class Container:
    """
    Injetor de Dependências.

    Uso:
        container = Container.get_instance()
        service = container.benchmark_service
    """

    _instance: Optional["Container"] = None

    def __init__(self):
        self._logger = logger.getChild("Container")
        self._logger.info("Container initialized")

    @classmethod
    def get_instance(cls) -> "Container":
        """Retorna instância singleton"""
        if cls._instance is None:
            cls._instance = Container()
        return cls._instance

    def reset(self):
        """Reseta container (para testes)"""
        self._logger.info("Container reset")
        self._instance = None
