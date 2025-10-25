# LLM Input/Output Logging Documentation

## Overview
Comprehensive logging system that captures all LLM interactions across the cognitive architecture pipeline, providing full visibility into what prompts are sent and what responses are received at each stage.

## Motivation
Understanding LLM behavior requires seeing:
- **What we ask**: Complete prompts including system instructions and user queries
- **What context we provide**: Session data, preferences, available tools
- **What we receive**: Full responses, not just parsed results
- **Performance metrics**: Token usage, response times, success rates

## Architecture

### Three Levels of LLM Logging

#### 1. **Core LLM Client Logging** (`llm_client.py`)
Logs at the API call level for ALL LLM invocations.

**Location**: `_call_gemini()` function (lines 153-233)

**Logs Captured**:
```
================================================================================
LLM INPUT
================================================================================
Context: {'layer': 'perception', 'user_id': 'default_user'}
System Prompt Length: 6689 chars
System Prompt Preview: You are a cognitive assistant designed to analyze...
--------------------------------------------------------------------------------
User Prompt Length: 53 chars
User Prompt:
Solve 2x + 3 = 7 and create a presentation
--------------------------------------------------------------------------------
Full Prompt Length: 6742 chars
================================================================================

================================================================================
LLM OUTPUT
================================================================================
Response Length: 2106 chars
Response:
{
  "primary_intent": "multi_task",
  "secondary_intents": ["solve_math", "create_presentation"],
  ...
}
================================================================================
```

**Key Data Points**:
- System prompt preview (first 200 chars)
- Full user prompt
- Complete response text
- Character and token counts
- Metadata/context provided

#### 2. **Perception Layer Logging** (`cognitive_layers/perception.py`)
Logs what the perception layer sends to and receives from the LLM.

**Location**: `perceive()` method (lines 101-134)

**Before LLM Call**:
```python
logger.info(
    "llm_input_prepared",
    stage="perception",
    layer="perception",
    user_query=user_input.query,
    user_query_length=len(user_input.query),
    context_provided=context,
    will_use_system_prompt=True
)
```

**After LLM Call**:
```python
logger.info(
    "llm_output_received",
    stage="perception",
    layer="perception",
    response_length=len(llm_response.text),
    response_preview=llm_response.text[:500],
    tokens_used=llm_response.tokens_used
)
```

**What This Captures**:
- User's original query
- Context dictionary (session_id, timestamp, priority)
- Response preview (first 500 chars)
- Token usage statistics

#### 3. **Decision Layer Logging** (`cognitive_layers/decision.py`)
Logs the decision-making process when LLM enhances action plans.

**Location**: `_enhance_with_llm()` method (lines 395-449)

**Before LLM Call**:
```python
logger.info(f"Decision Layer - LLM Input:")
logger.info(f"  Enhancement Prompt: {enhancement_prompt}")
logger.info(f"  Perception: {perception_str}")
logger.info(f"  Preferences: {list(preferences.keys())}")
logger.info(f"  Available Tools: {available_tools}")
logger.info(f"  Base Plan: {len(base_plan.actions)} actions")
```

**After LLM Call**:
```python
logger.info(f"Decision Layer - LLM Output:")
logger.info(f"  Response Length: {len(response_text)} chars")
logger.info(f"  Response Preview: {response_text[:500]}")
```

**What This Captures**:
- Enhancement prompt asking for plan improvements
- Current perception state (intents, entities)
- User preferences available for decision-making
- Available tools/capabilities
- Base action plan before enhancement
- LLM suggestions for improvements

## Log Output Formats

### Console Output (Development)
Human-readable format with visual separators:
```
================================================================================
LLM INPUT
================================================================================
Context: {'layer': 'perception'}
System Prompt Length: 6689 chars
...
```

### JSON Output (Production)
Structured format for log aggregation:
```json
{
  "timestamp": "2025-10-25T02:53:14.637256Z",
  "level": "info",
  "event": "llm_input_prepared",
  "layer": "perception",
  "user_query": "Solve 2x + 3 = 7",
  "user_query_length": 17,
  "context_provided": {
    "user_id": "default_user",
    "session_id": "34784b00-72aa-43dd-9da4-5ff0f45d1daf"
  }
}
```

## Complete LLM Call Flow

### Example: "Solve 2x + 3 = 7 and create a presentation"

```
┌─────────────────────────────────────────────────────────────┐
│ 1. PERCEPTION LAYER                                         │
├─────────────────────────────────────────────────────────────┤
│ LLM Input Prepared:                                         │
│   • User Query: "Solve 2x + 3 = 7 and create..."           │
│   • Context: {session_id, timestamp, priority}              │
│   • System Prompt: perception_llm system instructions       │
│                                                             │
│ ⬇️ API CALL TO GEMINI                                       │
│                                                             │
│ LLM Output Received:                                        │
│   • Response Length: 2106 chars                             │
│   • Parsed: primary_intent=multi_task                       │
│   • Entities: [equation: "2x+3=7", topic: "presentation"]   │
│   • Tokens Used: 527                                        │
└─────────────────────────────────────────────────────────────┘
                           ⬇️
┌─────────────────────────────────────────────────────────────┐
│ 2. DECISION LAYER                                           │
├─────────────────────────────────────────────────────────────┤
│ Decision LLM Input:                                         │
│   • Enhancement Prompt: "Primary intent: multi_task..."     │
│   • Perception: "Primary: multi_task, Secondary: [...]"     │
│   • Preferences: [font_size, background_color, ...]         │
│   • Available Tools: [math_agent, powerpoint, gmail]        │
│   • Base Plan: 5 actions                                    │
│                                                             │
│ ⬇️ API CALL TO GEMINI                                       │
│                                                             │
│ Decision LLM Output:                                        │
│   • Response Length: 3323 chars                             │
│   • Enhanced Plan: 5 actions with optimized params          │
│   • Confidence: 0.95                                        │
│   • Tokens Used: 831                                        │
└─────────────────────────────────────────────────────────────┘
```

## Key Metrics Captured

### Per LLM Call
- **Prompt Metrics**:
  - System prompt length
  - User prompt length
  - Full prompt length (combined)
  
- **Response Metrics**:
  - Response text length
  - Estimated token count
  - Actual token usage (from API)
  
- **Performance Metrics**:
  - API call duration (ms)
  - Success/failure status
  - Error messages (if failed)

### Aggregated Metrics (via structured logs)
- Total LLM calls per session
- Average response time per layer
- Token usage per pipeline stage
- Success rate by layer

## Usage Examples

### Viewing LLM Logs in Console
```bash
uv run python mcp-client.py

# Look for these sections:
# - "LLM INPUT" (bordered with ===)
# - "LLM OUTPUT" (bordered with ===)
# - "llm_input_prepared" (structlog event)
# - "llm_output_received" (structlog event)
```

### Filtering Logs by Layer
```bash
# Perception layer only
cat logs/cognitive_agent.log | grep "perception_layer"

# Decision layer only
cat logs/cognitive_agent.log | grep "Decision Layer"

# All LLM inputs
cat logs/cognitive_agent.log | grep "LLM INPUT" -A 20

# All LLM outputs
cat logs/cognitive_agent.log | grep "LLM OUTPUT" -A 10
```

### Analyzing Token Usage
```bash
# Extract token counts
cat logs/cognitive_agent.log | grep "tokens_used"

# Calculate total tokens per session
cat logs/cognitive_agent.log | grep "tokens_used" | awk '{sum+=$NF} END {print sum}'
```

## Testing

### Run LLM Logging Test Suite
```bash
uv run python tests/test_llm_logging.py
```

This test:
1. Sends queries that trigger multiple LLM calls
2. Verifies each stage logs input/output
3. Checks that system prompts are included
4. Validates token counting
5. Ensures timing metrics are captured

### Expected Test Output
```
🧪 Testing LLM Input/Output Logging
================================================================================
📝 Test Query: Solve 2x + 3 = 7 and create a presentation
--------------------------------------------------------------------------------

[You'll see detailed logs showing:]
  ✅ Perception Layer - LLM Input
  ✅ Perception Layer - LLM Output
  ✅ Decision Layer - LLM Input  
  ✅ Decision Layer - LLM Output

📊 Test Results
================================================================================
✅ Successful Actions: 4
⏱️  Execution Time: 10.62s
```

## Benefits

### For Development
- **Debug LLM behavior**: See exactly what prompts produce which responses
- **Optimize prompts**: Iterate on system prompts by seeing full context
- **Identify issues**: Spot when LLM misunderstands queries
- **Performance tuning**: Find slow LLM calls and optimize

### For Production
- **Audit trail**: Complete record of all AI interactions
- **Cost tracking**: Token usage per session for billing
- **Quality monitoring**: Detect degraded LLM responses
- **User support**: Reproduce exact LLM interactions for debugging

### For Research
- **Prompt engineering**: Analyze which prompts work best
- **Model comparison**: Test different LLMs with same prompts
- **Context analysis**: Study how context affects responses
- **Token optimization**: Reduce costs by finding efficient prompts

## Configuration

### Enable Detailed LLM Logging
```python
# In logger_config.py or at startup
configure_structlog(
    log_level="INFO",  # Or "DEBUG" for even more detail
    json_logs=False    # Human-readable format
)
```

### Adjust Log Verbosity

**Show Full Prompts** (default):
```python
# In llm_client.py, line 167
logger.info(f"User Prompt:\n{prompt}")  # Full prompt
```

**Show Preview Only**:
```python
# Modify to:
logger.info(f"User Prompt Preview:\n{prompt[:500]}...")  # First 500 chars
```

**Show Full Responses** (default):
```python
# In llm_client.py, line 194
logger.info(f"Response:\n{response_text}")  # Full response
```

**Show Preview Only**:
```python
# Modify to:
logger.info(f"Response Preview:\n{response_text[:500]}...")  # First 500 chars
```

## Security Considerations

### Sensitive Data Handling
- **User Queries**: May contain personal information
- **Context Data**: May include email addresses, names
- **Responses**: May contain generated content with PII

### Recommendations
1. **Production**: Use JSON logs with sensitive fields redacted
2. **Log Rotation**: Implement log retention policies
3. **Access Control**: Restrict log file permissions
4. **Encryption**: Encrypt logs at rest if required
5. **Anonymization**: Hash or mask PII before logging

### Example: Redacting Sensitive Data
```python
def sanitize_for_logging(text: str) -> str:
    """Remove or mask sensitive information"""
    # Mask email addresses
    text = re.sub(r'\b[\w.-]+@[\w.-]+\.\w+\b', '[EMAIL]', text)
    # Mask phone numbers
    text = re.sub(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', '[PHONE]', text)
    return text

# Use before logging
logger.info(f"User Query: {sanitize_for_logging(user_input.query)}")
```

## Troubleshooting

### Logs Not Appearing
1. Check log level: Must be INFO or DEBUG
2. Verify logger initialization: `configure_structlog()` called
3. Check file permissions: Logs written to `logs/cognitive_agent.log`
4. Verify imports: All layers importing correct logger

### Incomplete LLM Logs
1. Check for exceptions: Look for error logs
2. Verify LLM calls complete: Check for timeout errors
3. Review API responses: May be empty or malformed
4. Check token limits: May be truncating responses

### Performance Impact
- Logging adds ~5-10ms per LLM call
- Log file writes are async (non-blocking)
- Disk I/O may slow down on older systems
- Consider reducing verbosity in production

## Related Files
- `llm_client.py` - Core LLM logging (lines 153-233)
- `cognitive_layers/perception.py` - Perception logging (lines 101-134)
- `cognitive_layers/decision.py` - Decision logging (lines 395-449)
- `logger_config.py` - Structured logging configuration
- `tests/test_llm_logging.py` - Test suite for LLM logging
- `system_prompt.txt` - System prompt shown in logs

## Future Enhancements
- [ ] Add prompt templating system
- [ ] Implement prompt versioning
- [ ] Track prompt performance metrics
- [ ] Build prompt optimization tools
- [ ] Add A/B testing for prompts
- [ ] Create prompt library/registry
- [ ] Implement cost tracking per prompt type
- [ ] Add real-time prompt debugging UI
