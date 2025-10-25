"""
Centralized logging configuration for the Cognitive Architecture system.

Provides structured logging with both console and rotating file output,
configurable log levels, and layer-specific logging capabilities.
"""

import logging
import logging.handlers
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime
import json

# Default configuration
DEFAULT_LOG_LEVEL = "INFO"
DEFAULT_LOG_FILE = "logs/cognitive_agent.log" 
DEFAULT_MAX_SIZE_MB = 10
DEFAULT_BACKUP_COUNT = 5


class JSONFormatter(logging.Formatter):
    """
    Custom formatter that outputs structured JSON logs for better parsing.
    
    Each log record includes:
    - timestamp: ISO format datetime
    - level: Log level name
    - logger: Logger name (identifies component)
    - message: Primary log message
    - layer: Cognitive layer if specified
    - metadata: Additional context data
    """
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON."""
        log_data = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        
        # Add layer information if present
        if hasattr(record, 'layer'):
            log_data["layer"] = record.layer
            
        # Add metadata if present
        if hasattr(record, 'metadata'):
            log_data["metadata"] = record.metadata
            
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
            
        return json.dumps(log_data, ensure_ascii=False)


class CognitiveLogger:
    """
    Centralized logging manager for the cognitive architecture.
    
    Features:
    - Dual output: console + rotating file
    - Layer-specific logging (perception, memory, decision, action)
    - Structured JSON format for file logs
    - Human-readable format for console
    - Performance tracking capabilities
    - Thread-safe operations
    """
    
    def __init__(
        self,
        log_level: str = DEFAULT_LOG_LEVEL,
        log_file_path: str = DEFAULT_LOG_FILE,
        max_size_mb: int = DEFAULT_MAX_SIZE_MB,
        backup_count: int = DEFAULT_BACKUP_COUNT,
        log_to_console: bool = True,
        json_format: bool = True
    ):
        """
        Initialize the cognitive logging system.
        
        Args:
            log_level: Minimum log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_file_path: Path to the log file
            max_size_mb: Maximum size of each log file before rotation
            backup_count: Number of backup files to keep
            log_to_console: Whether to output logs to console
            json_format: Whether to use JSON format for file logs
        """
        self.log_level = getattr(logging, log_level.upper())
        self.log_file_path = Path(log_file_path)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.backup_count = backup_count
        self.log_to_console = log_to_console
        self.json_format = json_format
        
        # Create logs directory if it doesn't exist
        self.log_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize the root logger
        self._setup_root_logger()
        
        # Create layer-specific loggers
        self._setup_layer_loggers()
        
    def _setup_root_logger(self) -> None:
        """Configure the root logger with handlers and formatters."""
        root_logger = logging.getLogger()
        root_logger.setLevel(self.log_level)
        
        # Clear existing handlers to avoid duplicates
        root_logger.handlers.clear()
        
        # Add file handler with rotation
        file_handler = logging.handlers.RotatingFileHandler(
            filename=self.log_file_path,
            maxBytes=self.max_size_bytes,
            backupCount=self.backup_count,
            encoding='utf-8'
        )
        
        if self.json_format:
            file_handler.setFormatter(JSONFormatter())
        else:
            file_handler.setFormatter(logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            ))
        
        root_logger.addHandler(file_handler)
        
        # Add console handler if enabled
        if self.log_to_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(logging.Formatter(
                '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
                datefmt='%H:%M:%S'
            ))
            root_logger.addHandler(console_handler)
            
    def _setup_layer_loggers(self) -> None:
        """Create specialized loggers for each cognitive layer."""
        layers = ['perception', 'memory', 'decision', 'action', 'llm', 'main']
        
        for layer in layers:
            logger = logging.getLogger(f'cognitive.{layer}')
            logger.setLevel(self.log_level)
            # Inherit handlers from root logger
            
    def get_logger(self, name: str) -> logging.Logger:
        """
        Get a logger instance for a specific component.
        
        Args:
            name: Logger name (e.g., 'cognitive.perception', 'cognitive.action')
            
        Returns:
            Configured logger instance
        """
        return logging.getLogger(name)
        
    def log_layer_transition(
        self,
        from_layer: str,
        to_layer: str,
        input_data: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Log transitions between cognitive layers for pipeline tracking.
        
        Args:
            from_layer: Source layer name
            to_layer: Destination layer name  
            input_data: Data being passed between layers
            metadata: Additional context information
        """
        logger = logging.getLogger('cognitive.transitions')
        
        transition_data = {
            "from": from_layer,
            "to": to_layer,
            "timestamp": datetime.now().isoformat()
        }
        
        if input_data:
            transition_data["input_summary"] = str(input_data)[:200] + "..."
            
        if metadata:
            transition_data.update(metadata)
            
        logger.info(f"Layer transition: {from_layer} → {to_layer}", extra={
            "layer": "transition",
            "metadata": transition_data
        })
        
    def log_performance(
        self,
        operation: str,
        duration_ms: float,
        layer: str,
        success: bool = True,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Log performance metrics for operations.
        
        Args:
            operation: Name of the operation
            duration_ms: Execution duration in milliseconds
            layer: Which layer performed the operation
            success: Whether the operation succeeded
            metadata: Additional performance data
        """
        logger = logging.getLogger('cognitive.performance')
        
        perf_data = {
            "operation": operation,
            "duration_ms": duration_ms,
            "success": success,
            "timestamp": datetime.now().isoformat()
        }
        
        if metadata:
            perf_data.update(metadata)
            
        level = logging.INFO if success else logging.WARNING
        logger.log(level, f"Performance: {operation} took {duration_ms:.2f}ms", extra={
            "layer": layer,
            "metadata": perf_data
        })
        
    def log_llm_call(
        self,
        provider: str,
        model: str,
        prompt_length: int,
        response_length: int,
        tokens_used: int,
        duration_ms: float,
        success: bool = True,
        error: Optional[str] = None
    ) -> None:
        """
        Log LLM API calls with detailed metrics.
        
        Args:
            provider: LLM provider ('gemini' or 'ollama')
            model: Model name used
            prompt_length: Length of input prompt
            response_length: Length of response text
            tokens_used: Number of tokens consumed
            duration_ms: API call duration
            success: Whether call succeeded
            error: Error message if failed
        """
        logger = logging.getLogger('cognitive.llm')
        
        llm_data = {
            "provider": provider,
            "model": model,
            "prompt_length": prompt_length,
            "response_length": response_length,
            "tokens_used": tokens_used,
            "duration_ms": duration_ms,
            "timestamp": datetime.now().isoformat()
        }
        
        if error:
            llm_data["error"] = error
            
        level = logging.INFO if success else logging.ERROR
        status = "SUCCESS" if success else "FAILED"
        logger.log(level, f"LLM Call {status}: {provider}/{model} | {tokens_used} tokens | {duration_ms:.2f}ms", extra={
            "layer": "llm",
            "metadata": llm_data
        })


# Global logger instance
_cognitive_logger: Optional[CognitiveLogger] = None


def setup_logging(
    log_level: Optional[str] = None,
    log_file_path: Optional[str] = None,
    max_size_mb: Optional[int] = None,
    backup_count: Optional[int] = None,
    log_to_console: Optional[bool] = None
) -> CognitiveLogger:
    """
    Initialize the global logging system from environment variables or defaults.
    
    Args:
        log_level: Override default log level
        log_file_path: Override default log file path
        max_size_mb: Override default max file size
        backup_count: Override default backup count
        log_to_console: Override console logging setting
        
    Returns:
        Configured CognitiveLogger instance
    """
    global _cognitive_logger
    
    # Load from environment variables with fallbacks
    config = {
        "log_level": log_level or os.getenv("LOG_LEVEL", DEFAULT_LOG_LEVEL),
        "log_file_path": log_file_path or os.getenv("LOG_FILE_PATH", DEFAULT_LOG_FILE),
        "max_size_mb": max_size_mb or int(os.getenv("LOG_MAX_SIZE_MB", DEFAULT_MAX_SIZE_MB)),
        "backup_count": backup_count or int(os.getenv("LOG_BACKUP_COUNT", DEFAULT_BACKUP_COUNT)),
        "log_to_console": log_to_console or os.getenv("LOG_TO_CONSOLE", "true").lower() == "true"
    }
    
    _cognitive_logger = CognitiveLogger(**config)
    
    # Log the initialization
    logger = _cognitive_logger.get_logger('cognitive.system')
    logger.info(f"Cognitive logging system initialized | Level: {config['log_level']} | File: {config['log_file_path']}")
    
    return _cognitive_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance. Initializes logging system if not already done.
    
    Args:
        name: Logger name (e.g., 'cognitive.perception')
        
    Returns:
        Logger instance
    """
    global _cognitive_logger
    
    if _cognitive_logger is None:
        _cognitive_logger = setup_logging()
        
    return _cognitive_logger.get_logger(name)


def get_cognitive_logger() -> CognitiveLogger:
    """
    Get the global CognitiveLogger instance.
    
    Returns:
        CognitiveLogger instance
        
    Raises:
        RuntimeError: If logging system not initialized
    """
    global _cognitive_logger
    
    if _cognitive_logger is None:
        _cognitive_logger = setup_logging()
        
    return _cognitive_logger


# Convenience functions for common logging patterns
def log_layer_start(layer: str, operation: str, **kwargs) -> None:
    """Log the start of a cognitive layer operation."""
    logger = get_logger(f'cognitive.{layer}')
    logger.info(f"Starting {operation}", extra={"layer": layer, "metadata": kwargs})


def log_layer_end(layer: str, operation: str, success: bool = True, **kwargs) -> None:
    """Log the completion of a cognitive layer operation."""
    logger = get_logger(f'cognitive.{layer}')
    level = logging.INFO if success else logging.ERROR
    status = "completed" if success else "failed"
    logger.log(level, f"{operation} {status}", extra={"layer": layer, "metadata": kwargs})


def log_error(layer: str, error: Exception, operation: str = "", **kwargs) -> None:
    """Log an error with full context."""
    logger = get_logger(f'cognitive.{layer}')
    logger.error(f"Error in {operation}: {str(error)}", 
                exc_info=True, 
                extra={"layer": layer, "metadata": kwargs})


# Export main functions and classes
__all__ = [
    'CognitiveLogger',
    'setup_logging', 
    'get_logger',
    'get_cognitive_logger',
    'log_layer_start',
    'log_layer_end', 
    'log_error'
]