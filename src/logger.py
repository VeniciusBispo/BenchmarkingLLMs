"""
Logger estruturado com suporte a JSON.
Configuração centralizada de logging para o sistema.
"""

import logging
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any


class JsonFormatter(logging.Formatter):
    """Formatter customizado que gera logs em JSON"""

    def format(self, record: logging.LogRecord) -> str:
        """Formata record como JSON"""
        log_data = {
            "timestamp": datetime.now().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Adiciona extra fields se presentes
        if hasattr(record, "extra_data"):
            log_data.update(record.extra_data)

        # Adiciona exception info se houver
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_data, default=str)


class StructuredLogger:
    """Logger estruturado com JSON e rastreamento de contexto"""

    def __init__(
        self,
        log_dir: str = "logs",
        log_level: str = "INFO",
        json_format: bool = True,
    ):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)

        self.logger = logging.getLogger("benchmarking_llms")
        self.logger.setLevel(getattr(logging, log_level))

        # Remove handlers existentes
        self.logger.handlers = []

        # Configurar formatter
        formatter: logging.Formatter
        if json_format:
            formatter = JsonFormatter()
        else:
            formatter = logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )

        # File handler
        fh = logging.FileHandler(self.log_dir / "benchmarking.log", encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(formatter)
        self.logger.addHandler(fh)

        # Console handler (apenas WARNING+)
        ch = logging.StreamHandler()
        ch.setLevel(logging.WARNING)
        ch.setFormatter(formatter)
        self.logger.addHandler(ch)

    def _log(
        self,
        level: int,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
        exc_info: bool = False,
    ):
        """Log interno com suporte a extra fields"""
        record = self.logger.makeRecord(
            self.logger.name,
            level,
            "(unknown file)",
            0,
            message,
            (),
            sys.exc_info() if exc_info else None,
        )

        if extra:
            record.extra_data = extra

        self.logger.handle(record)

    def info(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log de informação"""
        self._log(logging.INFO, message, extra)

    def warning(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log de aviso"""
        self._log(logging.WARNING, message, extra)

    def error(
        self,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
        exc_info: bool = False,
    ):
        """Log de erro"""
        self._log(logging.ERROR, message, extra, exc_info)

    def exception(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log de exceção"""
        self._log(logging.ERROR, message, extra, exc_info=True)

    def debug(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """Log de debug"""
        self._log(logging.DEBUG, message, extra)

    def getChild(self, name: str):
        """Cria logger filho"""
        return self.logger.getChild(name)


# Instância global
logger = StructuredLogger()
