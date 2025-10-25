# Structlog Integration Documentation

## Overview

The project now uses **`structlog`** for structured, context-rich, and traceable logging across all cognitive layers. This implementation follows structlog best practices to ensure complete observability of the cognitive pipeline.

## Features

### ✨ Key Capabilities

- **Structured Logging**: All logs are JSON-serializable with consistent field names
- **Context Tracking**: Session ID and trace ID tracked throughout the request lifecycle
- **Performance Monitoring**: Automatic timing for all operations
- **Dual Output Modes**:
  - Development: Colorized console logs (human-readable)
  - Production: JSON logs (machine-readable)
- **Complete Traceability**: Every phase of the cognitive pipeline is logged

## Configuration

### Basic Setup

```python
from logger_config import configure_structlog, get_logger

# Development mode (colorized console)
configure_structlog(
    log_level="INFO",
    json_logs=False,
    log_file="logs/cognitive_agent.json"
)

# Production mode (JSON logs)
configure_structlog(
    log_level="INFO",
    json_logs=True,
    log_file="logs/cognitive_agent.json"
)

# Get a logger for your component
logger = get_logger("my_component", session_id="abc123")
```

## Log Events Coverage

### 🔍 Complete Cognitive Pipeline Events

| Event | Stage | Component | Description |
|-------|-------|-----------|-------------|
| `user_input_received` | user_input | perception_layer | User query captured |
| `fact_extraction_invoked` | fact_extraction | perception_layer | Perception LLM called |
| `facts_extracted` | fact_extraction | perception_layer | Entities extracted |
| `user_preferences_retrieved` | memory | memory_layer | Preferences loaded |
| `llm_decisioning_invoked` | decisioning | decision_layer | Decision planning started |
| `llm_output_received` | decisioning | decision_layer | Action plan created |
| `action_invoked` | action | action_layer | Tool execution started |
| `action_completed` | action | action_layer | Tool execution finished |
| `response_generated` | response | cognitive_client | Final response prepared |
| `final_output_sent` | final_output | cognitive_client | Response delivered |

### 📊 Standard Log Fields

Every log entry includes:

```json
{
  "timestamp": "2025-10-25T01:23:45.678901",
  "level": "info",
  "event": "user_input_received",
  "stage": "user_input",
  "component": "perception_layer",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "trace_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "app": "cognitive_architecture",
  "filename": "perception.py",
  "lineno": 123,
  "func_name": "perceive",
  "message": "user input received",
  ...additional context...
}
```

## Usage Examples

### 1. Basic Logging

```python
from logger_config import get_logger

logger = get_logger("my_component")
logger.info("operation_completed", count=42, status="success")
```

### 2. Context Binding

```python
# Bind context once, use throughout
logger = get_logger("my_component").bind(
    session_id="abc123",
    user_id="user_456"
)

logger.info("processing_started")
logger.info("processing_completed", duration_ms=123.45)
```

### 3. Automatic Timing with Context Manager

```python
from logger_config import LogDuration

with LogDuration(logger, "llm_call", model="gemini"):
    result = call_llm()  # Duration automatically logged
```

### 4. Function Timing Decorator

```python
from logger_config import log_function_call

@log_function_call(logger, "solve_equation")
def solve(equation: str):
    return solve_equation(equation)
```

### 5. Error Logging with Stack Traces

```python
try:
    risky_operation()
except Exception as e:
    logger.error(
        "operation_failed",
        error=str(e),
        error_type=type(e).__name__,
        exc_info=True  # Include full stack trace
    )
```

## Best Practices

### ✅ DO

- Use consistent event names (snake_case)
- Include `stage` field to indicate pipeline phase
- Add `component` field to identify source layer
- Use `duration_ms` for timing information
- Include contextual metadata relevant to the event
- Bind session/trace IDs at the start of requests
- Use structured data (dicts, lists) instead of formatted strings

### ❌ DON'T

- Don't log sensitive information (passwords, tokens)
- Don't use string formatting in log messages
- Don't create new loggers in hot paths (cache them)
- Don't log entire objects (extract relevant fields)
- Don't exceed reasonable log volume (avoid tight loops)

## Testing

Run the comprehensive test to verify all log events:

```bash
uv run python tests/test_structlog_integration.py
```

This will:
1. Initialize the cognitive architecture
2. Process test queries through all layers
3. Verify all required log events are emitted
4. Generate detailed logs in `logs/test_structlog.json`

## Migration from Old Logging

### Before (stdlib logging)
```python
import logging
logger = logging.getLogger('component')
logger.info(f"Processing query: {query}")
```

### After (structlog)
```python
from logger_config import get_logger
logger = get_logger('component')
logger.info("processing_query", query=query[:100], query_length=len(query))
```

## Log Analysis

### View Logs

```bash
# Development logs (colorized)
tail -f logs/cognitive_agent.log

# Production logs (JSON)
cat logs/cognitive_agent.json | jq '.[] | select(.event == "user_input_received")'
```

### Query Specific Events

```bash
# Find all errors
jq 'select(.level == "error")' logs/cognitive_agent.json

# Track specific session
jq 'select(.session_id == "abc123")' logs/cognitive_agent.json

# Find slow operations
jq 'select(.duration_ms > 1000)' logs/cognitive_agent.json

# Count events by type
jq -r '.event' logs/cognitive_agent.json | sort | uniq -c
```

## Performance Impact

- Minimal overhead in production (< 1ms per log entry)
- Asynchronous I/O for file writes
- Logger caching eliminates repeated initialization
- Context binding is cheap (no-copy references)

## Configuration Options

### Environment Variables

```bash
# Log level
export LOG_LEVEL=DEBUG  # DEBUG, INFO, WARNING, ERROR, CRITICAL

# Output format
export JSON_LOGS=true   # true for JSON, false for console

# Log file location
export LOG_FILE=logs/cognitive_agent.json
```

### Programmatic Configuration

```python
configure_structlog(
    log_level="INFO",           # Minimum log level
    json_logs=False,             # JSON output mode
    log_file="logs/app.json"    # Output file path
)
```

## Troubleshooting

### Issue: Logs not appearing

**Solution**: Check log level configuration
```python
configure_structlog(log_level="DEBUG")
```

### Issue: Context not propagating

**Solution**: Bind context to logger instance
```python
logger = logger.bind(session_id=session_id)
```

### Issue: Performance degradation

**Solution**: Reduce log verbosity or enable async logging
```python
# Use INFO instead of DEBUG in production
configure_structlog(log_level="INFO")
```

## Additional Resources

- [Structlog Documentation](https://www.structlog.org/)
- [Logging Best Practices](https://www.structlog.org/en/stable/logging-best-practices.html)
- [JSON Logging Patterns](https://www.structlog.org/en/stable/processors.html#json)

## Support

For questions or issues with the logging system:
1. Check this documentation
2. Review `logger_config.py` for implementation details
3. Run `tests/test_structlog_integration.py` to verify setup
4. Examine `logs/cognitive_agent.json` for log examples
