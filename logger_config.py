"""
Structlog-based logging configuration for the Cognitive Architecture system.

Provides structured, context-rich, and traceable logging following structlog best practices.
Supports both human-readable console output and machine-readable JSON logs.
"""

import sys
import logging
from pathlib import Path
from typing import Optional
import structlog
from structlog.types import EventDict, Processor


# Ensure logs directory exists
LOGS_DIR = Path("logs")
LOGS_DIR.mkdir(exist_ok=True)


def add_app_context(logger, method_name: str, event_dict: EventDict) -> EventDict:
    """Add application-level context to all log entries."""
    event_dict["app"] = "cognitive_architecture"
    return event_dict


def add_session_context(logger, method_name: str, event_dict: EventDict) -> EventDict:
    """Add session-level context from contextvars if available."""
    # Session ID and trace ID will be bound per request
    return event_dict


def configure_structlog(
    log_level: str = "INFO",
    json_logs: bool = False,
    log_file: Optional[str] = "logs/cognitive_agent.json"
) -> None:
    """
    Configure structlog with best practices for production observability.
    
    Args:
        log_level: Minimum log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        json_logs: If True, output JSON logs (machine-readable). If False, use colored console logs (human-readable)
        log_file: Path to log file (used when json_logs=True)
    
    Features:
        - Structured logging with consistent field names
        - Context variable integration
        - Timestamping with ISO format
        - Call site information (file, line number, function)
        - Exception formatting with stack traces
        - Dual output: console and file
    """
    
    # Convert log level string to logging constant
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        level=numeric_level,
        stream=sys.stdout,
    )
    
    # Shared processors for both renderers
    shared_processors: list[Processor] = [
        # Add contextvars (session_id, trace_id, etc.)
        structlog.contextvars.merge_contextvars,
        # Add app context
        add_app_context,
        # Add log level
        structlog.processors.add_log_level,
        # Add logger name
        structlog.stdlib.add_logger_name,
        # Add timestamp in ISO format
        structlog.processors.TimeStamper(fmt="iso"),
        # Add call site information (file, line, function)
        structlog.processors.CallsiteParameterAdder(
            parameters=[
                structlog.processors.CallsiteParameter.FILENAME,
                structlog.processors.CallsiteParameter.LINENO,
                structlog.processors.CallsiteParameter.FUNC_NAME,
            ]
        ),
        # Stack info processor
        structlog.processors.StackInfoRenderer(),
        # Exception formatting
        structlog.processors.format_exc_info,
    ]
    
    # Configure renderer based on output format
    if json_logs:
        # Production mode: JSON logs for machine parsing
        processors = shared_processors + [
            structlog.processors.JSONRenderer(sort_keys=True)
        ]
        
        # Setup file handler for JSON logs
        if log_file:
            file_handler = logging.FileHandler(log_file, mode='a', encoding='utf-8')
            file_handler.setLevel(numeric_level)
            logging.root.addHandler(file_handler)
    else:
        # Development mode: Colorized console logs for humans
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(
                colors=True,
                exception_formatter=structlog.dev.plain_traceback
            )
        ]
    
    # Configure structlog
    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(component: str, **initial_context) -> structlog.stdlib.BoundLogger:
    """
    Get a structured logger for a specific component.
    
    Args:
        component: Component name (e.g., "perception_layer", "decision_layer")
        **initial_context: Initial context to bind to the logger
    
    Returns:
        Configured structlog logger with bound context
    
    Example:
        >>> logger = get_logger("perception_layer", session_id="abc123")
        >>> logger.info("processing_started", input_length=42)
    """
    logger = structlog.get_logger(component)
    
    # Bind initial context
    if initial_context:
        logger = logger.bind(**initial_context)
    
    return logger


# Timing context manager for automatic duration logging
class LogDuration:
    """
    Context manager to automatically log execution duration.
    
    Example:
        >>> with LogDuration(logger, "llm_call", model="gemini"):
        ...     result = call_llm()
    """
    
    def __init__(self, logger: structlog.stdlib.BoundLogger, event: str, **context):
        self.logger = logger
        self.event = event
        self.context = context
        self.start_time = None
    
    def __enter__(self):
        import time
        self.start_time = time.perf_counter()
        self.logger.debug(f"{self.event}_started", **self.context)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        import time
        duration_ms = (time.perf_counter() - self.start_time) * 1000
        
        if exc_type is None:
            self.logger.info(
                f"{self.event}_completed",
                duration_ms=round(duration_ms, 2),
                **self.context
            )
        else:
            self.logger.error(
                f"{self.event}_failed",
                duration_ms=round(duration_ms, 2),
                error=str(exc_val),
                **self.context
            )
        
        return False  # Don't suppress exceptions


# Decorator for automatic function timing
def log_function_call(logger: structlog.stdlib.BoundLogger, event_name: Optional[str] = None):
    """
    Decorator to automatically log function calls with timing.
    
    Example:
        >>> @log_function_call(logger, "solve_equation")
        >>> def solve(equation: str):
        ...     return solve_equation(equation)
    """
    def decorator(func):
        import functools
        import time
        
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            event = event_name or func.__name__
            start_time = time.perf_counter()
            
            logger.debug(f"{event}_invoked", function=func.__name__)
            
            try:
                result = func(*args, **kwargs)
                duration_ms = (time.perf_counter() - start_time) * 1000
                logger.info(
                    f"{event}_completed",
                    function=func.__name__,
                    duration_ms=round(duration_ms, 2)
                )
                return result
            except Exception as e:
                duration_ms = (time.perf_counter() - start_time) * 1000
                logger.error(
                    f"{event}_failed",
                    function=func.__name__,
                    duration_ms=round(duration_ms, 2),
                    error=str(e),
                    exc_info=True
                )
                raise
        
        return wrapper
    return decorator


__all__ = [
    'configure_structlog',
    'get_logger',
    'LogDuration',
    'log_function_call',
]
