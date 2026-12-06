"""Structured application logging configuration."""

import json
import logging
import sys
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[0] is not None:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class HealthCheckAccessFilter(logging.Filter):
    """Suppress routine 200 OK access logs for health endpoints."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if ('"GET /health ' in message or '"GET /health/ready ' in message) and " 200" in message:
            return False
        return True


def configure_logging(log_level: str = "INFO") -> None:
    """Configure root and server logging with structured JSON output."""
    level = getattr(logging, log_level.upper(), logging.INFO)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    uvicorn_access = logging.getLogger("uvicorn.access")
    uvicorn_access.filters.clear()
    if level > logging.DEBUG:
        uvicorn_access.addFilter(HealthCheckAccessFilter())
