"""Structured logging configuration."""

import logging
import sys
from typing import Any

import structlog
from structlog.processors import (
    TimeStamper,
    StackInfoRenderer,
    format_exc_info,
)
from structlog.stdlib import (
    LoggerFactory,
    add_log_level,
    add_logger_name,
)

from dee.config import get_settings

settings = get_settings()


def configure_logging():
    """Configure structured logging."""
    
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.DEBUG if settings.debug else logging.INFO,
    )
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            # Add timestamp
            TimeStamper(fmt="iso", utc=True),
            # Add log level
            add_log_level,
            # Add logger name
            add_logger_name,
            # Stack info
            StackInfoRenderer(),
            # Format exceptions
            format_exc_info,
            # JSON output in production, console in dev
            structlog.dev.ConsoleRenderer() if settings.debug 
            else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.DEBUG if settings.debug else logging.INFO
        ),
        context_class=dict,
        logger_factory=LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = __name__) -> structlog.BoundLogger:
    """Get a structured logger."""
    return structlog.get_logger(name)


# Request ID processor
class RequestIDProcessor:
    """Add request ID to log context."""
    
    def __call__(self, logger: Any, method_name: str, event_dict: Any) -> Any:
        # Request ID is added by the context variable processor
        return event_dict


# Org ID processor
class OrgIDProcessor:
    """Add organization ID to log context."""
    
    def __call__(self, logger: Any, method_name: str, event_dict: Any) -> Any:
        # Organization ID would be added from request context
        return event_dict
