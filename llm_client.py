"""
Unified LLM client with dual backend support for Cognitive Architecture.

Provides a single interface for calling either Gemini or Ollama LLMs
based on environment configuration. Handles all LLM interactions for
cognitive layers with comprehensive error handling and logging.
"""

import os
import asyncio
import time
import json
import requests
from typing import Dict, Any, Optional, Union, List
from datetime import datetime
from dotenv import load_dotenv
from google import genai

from models import LLMResponse, LLMConfig, LLMProvider
from logger import get_logger, get_cognitive_logger

# Load environment variables
load_dotenv()

# =============================================================================
# CONFIGURATION AND GLOBALS
# =============================================================================

# LLM Provider Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()
if LLM_PROVIDER not in ["gemini", "ollama"]:
    raise ValueError(f"Invalid LLM_PROVIDER: {LLM_PROVIDER}. Must be 'gemini' or 'ollama'")

# Gemini Configuration
GEMINI_API_KEY = os.getenv("API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")
GEMINI_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.0"))
GEMINI_MAX_TOKENS = int(os.getenv("GEMINI_MAX_TOKENS", "2048"))

# Ollama Configuration  
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gpt-oss120b")
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.0"))
OLLAMA_MAX_TOKENS = int(os.getenv("OLLAMA_MAX_TOKENS", "2048"))
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))

# Request Timeouts
DEFAULT_TIMEOUT = int(os.getenv("LLM_REQUEST_TIMEOUT", "180"))

# System Prompt Path
SYSTEM_PROMPT_PATH = os.getenv("SYSTEM_PROMPT_PATH", "system_prompt.txt")

# Initialize logger
logger = get_logger('cognitive.llm')

# Initialize Gemini client if using Gemini
_gemini_client: Optional[genai.Client] = None
if LLM_PROVIDER == "gemini":
    if not GEMINI_API_KEY:
        raise ValueError("API_KEY not found in environment variables for Gemini provider")
    _gemini_client = genai.Client(api_key=GEMINI_API_KEY)
    logger.info(f"Initialized Gemini client | Model: {GEMINI_MODEL}")
elif LLM_PROVIDER == "ollama":
    logger.info(f"Configured for Ollama | URL: {OLLAMA_URL} | Model: {OLLAMA_MODEL}")

# System prompt cache
_system_prompt_cache: Optional[str] = None


# =============================================================================
# SYSTEM PROMPT MANAGEMENT
# =============================================================================

def load_system_prompt() -> str:
    """
    Load the unified system prompt from file.
    
    Returns:
        System prompt text
        
    Raises:
        FileNotFoundError: If system prompt file doesn't exist
        IOError: If file cannot be read
    """
    global _system_prompt_cache
    
    if _system_prompt_cache is not None:
        return _system_prompt_cache
    
    try:
        with open(SYSTEM_PROMPT_PATH, 'r', encoding='utf-8') as f:
            _system_prompt_cache = f.read().strip()
        
        logger.info(f"Loaded system prompt from {SYSTEM_PROMPT_PATH} | Length: {len(_system_prompt_cache)} chars")
        return _system_prompt_cache
        
    except FileNotFoundError:
        logger.error(f"System prompt file not found: {SYSTEM_PROMPT_PATH}")
        # Return a basic fallback prompt
        _system_prompt_cache = "You are a helpful AI assistant."
        return _system_prompt_cache
    except Exception as e:
        logger.error(f"Error loading system prompt: {e}")
        _system_prompt_cache = "You are a helpful AI assistant."
        return _system_prompt_cache


def reload_system_prompt() -> str:
    """
    Force reload of system prompt from file.
    
    Returns:
        Updated system prompt text
    """
    global _system_prompt_cache
    _system_prompt_cache = None
    return load_system_prompt()


# =============================================================================
# GEMINI BACKEND IMPLEMENTATION
# =============================================================================

async def _call_gemini(
    prompt: str,
    temperature: float = GEMINI_TEMPERATURE,
    max_tokens: int = GEMINI_MAX_TOKENS,
    system_prompt: Optional[str] = None,
    timeout: int = DEFAULT_TIMEOUT,
    metadata: Optional[Dict[str, Any]] = None
) -> LLMResponse:
    """
    Call Gemini API using existing implementation patterns from mcp-client.py.
    
    Args:
        prompt: User prompt or query
        temperature: Sampling temperature (0.0 to 2.0)
        max_tokens: Maximum tokens to generate
        system_prompt: System prompt (if None, loads from file)
        timeout: Request timeout in seconds
        metadata: Additional metadata for logging
        
    Returns:
        LLMResponse with generated text and metadata
        
    Raises:
        RuntimeError: If API call fails or times out
        ValueError: If invalid parameters provided
    """
    if _gemini_client is None:
        raise RuntimeError("Gemini client not initialized")
    
    start_time = time.time()
    
    try:
        logger.info(f"Calling Gemini | Model: {GEMINI_MODEL} | Temp: {temperature} | Max tokens: {max_tokens}")
        
        # Use system prompt from parameter or load from file
        if system_prompt is None:
            system_prompt = load_system_prompt()
        
        # Combine system prompt and user prompt
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        
        # Log the full input being sent to LLM
        logger.info("=" * 80)
        logger.info("LLM INPUT")
        logger.info("=" * 80)
        if metadata:
            logger.info(f"Context: {metadata}")
        logger.info(f"System Prompt Length: {len(system_prompt)} chars")
        logger.info(f"System Prompt Preview: {system_prompt[:200]}...")
        logger.info("-" * 80)
        logger.info(f"User Prompt Length: {len(prompt)} chars")
        logger.info(f"User Prompt:\n{prompt}")
        logger.info("-" * 80)
        logger.info(f"Full Prompt Length: {len(full_prompt)} chars")
        logger.info("=" * 80)
        
        # Make API call with timeout (adapted from generate_with_timeout in mcp-client.py)
        loop = asyncio.get_event_loop()
        
        response = await asyncio.wait_for(
            loop.run_in_executor(
                None,
                lambda: _gemini_client.models.generate_content(
                    model=GEMINI_MODEL,
                    contents=full_prompt
                )
            ),
            timeout=timeout
        )
        
        # Extract response text
        response_text = response.text if hasattr(response, 'text') else str(response)
        
        # Log the full output received from LLM
        logger.info("=" * 80)
        logger.info("LLM OUTPUT")
        logger.info("=" * 80)
        logger.info(f"Response Length: {len(response_text)} chars")
        logger.info(f"Response:\n{response_text}")
        logger.info("=" * 80)
        
        # Calculate metrics
        duration_ms = (time.time() - start_time) * 1000
        prompt_length = len(full_prompt)
        response_length = len(response_text)
        
        # Estimate tokens (rough approximation: 1 token ≈ 4 characters)
        tokens_used = int((prompt_length + response_length) / 4)
        
        # Log the successful call
        get_cognitive_logger().log_llm_call(
            provider="gemini",
            model=GEMINI_MODEL,
            prompt_length=prompt_length,
            response_length=response_length,
            tokens_used=tokens_used,
            duration_ms=duration_ms,
            success=True
        )
        
        if metadata:
            logger.info(f"Gemini call metadata: {metadata}")
        
        return LLMResponse(
            text=response_text,
            tokens_used=tokens_used,
            model=GEMINI_MODEL,
            provider=LLMProvider.GEMINI,
            temperature=temperature,
            response_time_ms=duration_ms,
            raw_response={"response": str(response)} if hasattr(response, '__dict__') else None
        )
        
    except asyncio.TimeoutError:
        duration_ms = (time.time() - start_time) * 1000
        error_msg = f"Gemini API timeout after {timeout} seconds"
        logger.error(error_msg)
        
        get_cognitive_logger().log_llm_call(
            provider="gemini",
            model=GEMINI_MODEL,
            prompt_length=len(prompt),
            response_length=0,
            tokens_used=0,
            duration_ms=duration_ms,
            success=False,
            error=error_msg
        )
        
        raise RuntimeError(error_msg)
        
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        error_msg = f"Gemini API error: {str(e)}"
        logger.error(error_msg, exc_info=True)
        
        get_cognitive_logger().log_llm_call(
            provider="gemini",
            model=GEMINI_MODEL,
            prompt_length=len(prompt),
            response_length=0,
            tokens_used=0,
            duration_ms=duration_ms,
            success=False,
            error=error_msg
        )
        
        raise RuntimeError(error_msg)


# =============================================================================
# OLLAMA BACKEND IMPLEMENTATION
# =============================================================================

def _call_ollama(
    prompt: str,
    temperature: float = OLLAMA_TEMPERATURE,
    max_tokens: int = OLLAMA_MAX_TOKENS,
    system_prompt: Optional[str] = None,
    timeout: int = OLLAMA_TIMEOUT,
    metadata: Optional[Dict[str, Any]] = None
) -> LLMResponse:
    """
    Call Ollama API with gpt-oss120b model.
    
    API Endpoint: POST http://localhost:11434/api/generate
    
    Request Format:
    {
        "model": "gpt-oss120b",
        "prompt": "...",
        "system": "...",  # optional
        "temperature": 0.0,
        "options": {
            "num_predict": 2048
        },
        "stream": false
    }
    
    Response Format:
    {
        "model": "gpt-oss120b",
        "response": "...",
        "done": true,
        "total_duration": 1234567890,
        "eval_count": 150
    }
    
    Args:
        prompt: User prompt or query
        temperature: Sampling temperature (0.0 to 2.0)
        max_tokens: Maximum tokens to generate
        system_prompt: System prompt (if None, loads from file)
        timeout: Request timeout in seconds
        metadata: Additional metadata for logging
        
    Returns:
        LLMResponse with generated text and metadata
        
    Raises:
        RuntimeError: If API call fails or server unreachable
        ValueError: If invalid parameters provided
    """
    start_time = time.time()
    
    try:
        logger.info(f"Calling Ollama | Model: {OLLAMA_MODEL} | Temp: {temperature} | Max tokens: {max_tokens}")
        
        # Use system prompt from parameter or load from file
        if system_prompt is None:
            system_prompt = load_system_prompt()
        
        # Prepare request payload
        payload = {
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "temperature": temperature,
            "options": {
                "num_predict": max_tokens
            },
            "stream": False  # Non-streaming for simplicity
        }
        
        # Add system prompt if provided
        if system_prompt:
            payload["system"] = system_prompt
        
        # Make API request
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json=payload,
            timeout=timeout
        )
        response.raise_for_status()
        
        # Parse response
        data = response.json()
        
        if not data.get("done", False):
            raise RuntimeError("Ollama response indicates generation not completed")
        
        response_text = data.get("response", "")
        if not response_text:
            raise RuntimeError("Empty response from Ollama")
        
        # Extract metrics
        duration_ms = (time.time() - start_time) * 1000
        prompt_length = len(prompt)
        response_length = len(response_text)
        tokens_used = data.get("eval_count", int((prompt_length + response_length) / 4))
        
        # Log the successful call
        get_cognitive_logger().log_llm_call(
            provider="ollama",
            model=OLLAMA_MODEL,
            prompt_length=prompt_length,
            response_length=response_length,
            tokens_used=tokens_used,
            duration_ms=duration_ms,
            success=True
        )
        
        if metadata:
            logger.info(f"Ollama call metadata: {metadata}")
        
        return LLMResponse(
            text=response_text,
            tokens_used=tokens_used,
            model=OLLAMA_MODEL,
            provider=LLMProvider.OLLAMA,
            temperature=temperature,
            response_time_ms=duration_ms,
            raw_response=data
        )
        
    except requests.exceptions.Timeout:
        duration_ms = (time.time() - start_time) * 1000
        error_msg = f"Ollama request timed out after {timeout} seconds"
        logger.error(error_msg)
        
        get_cognitive_logger().log_llm_call(
            provider="ollama",
            model=OLLAMA_MODEL,
            prompt_length=len(prompt),
            response_length=0,
            tokens_used=0,
            duration_ms=duration_ms,
            success=False,
            error=error_msg
        )
        
        raise RuntimeError(f"{error_msg} - is the server running?")
    
    except requests.exceptions.ConnectionError:
        duration_ms = (time.time() - start_time) * 1000
        error_msg = f"Cannot connect to Ollama at {OLLAMA_URL}"
        logger.error(error_msg)
        
        get_cognitive_logger().log_llm_call(
            provider="ollama",
            model=OLLAMA_MODEL,
            prompt_length=len(prompt),
            response_length=0,
            tokens_used=0,
            duration_ms=duration_ms,
            success=False,
            error=error_msg
        )
        
        raise RuntimeError(f"Ollama server not reachable at {OLLAMA_URL}")
    
    except requests.exceptions.HTTPError as e:
        duration_ms = (time.time() - start_time) * 1000
        error_msg = f"Ollama API error: {e.response.status_code} - {e.response.text}"
        logger.error(error_msg)
        
        get_cognitive_logger().log_llm_call(
            provider="ollama",
            model=OLLAMA_MODEL,
            prompt_length=len(prompt),
            response_length=0,
            tokens_used=0,
            duration_ms=duration_ms,
            success=False,
            error=error_msg
        )
        
        raise RuntimeError(f"Ollama API error: {e.response.text}")
    
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        error_msg = f"Unexpected Ollama error: {str(e)}"
        logger.error(error_msg, exc_info=True)
        
        get_cognitive_logger().log_llm_call(
            provider="ollama",
            model=OLLAMA_MODEL,
            prompt_length=len(prompt),
            response_length=0,
            tokens_used=0,
            duration_ms=duration_ms,
            success=False,
            error=error_msg
        )
        
        raise RuntimeError(f"Ollama call failed: {str(e)}")


# =============================================================================
# UNIFIED LLM INTERFACE
# =============================================================================

async def call_llm(
    prompt: str,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
    timeout: Optional[int] = None,
    metadata: Optional[Dict[str, Any]] = None,
    provider_override: Optional[str] = None
) -> LLMResponse:
    """
    Unified interface for calling any LLM backend.
    
    Automatically routes to the correct backend based on LLM_PROVIDER
    environment variable or provider_override parameter.
    
    Args:
        prompt: User prompt or query
        temperature: Sampling temperature (uses provider default if None)
        max_tokens: Maximum tokens to generate (uses provider default if None)
        system_prompt: System prompt (loads from file if None)
        timeout: Request timeout in seconds (uses provider default if None)
        metadata: Additional metadata for logging and tracking
        provider_override: Override configured provider ('gemini' or 'ollama')
        
    Returns:
        LLMResponse with generated text and metadata
        
    Raises:
        ValueError: If invalid provider specified
        RuntimeError: If LLM call fails
    """
    # Determine which provider to use
    provider = provider_override or LLM_PROVIDER
    
    if provider not in ["gemini", "ollama"]:
        raise ValueError(f"Invalid LLM provider: {provider}. Must be 'gemini' or 'ollama'")
    
    # Set provider-specific defaults
    if provider == "gemini":
        temperature = temperature if temperature is not None else GEMINI_TEMPERATURE
        max_tokens = max_tokens if max_tokens is not None else GEMINI_MAX_TOKENS
        timeout = timeout if timeout is not None else DEFAULT_TIMEOUT
        
        return await _call_gemini(
            prompt=prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            system_prompt=system_prompt,
            timeout=timeout,
            metadata=metadata
        )
        
    elif provider == "ollama":
        temperature = temperature if temperature is not None else OLLAMA_TEMPERATURE
        max_tokens = max_tokens if max_tokens is not None else OLLAMA_MAX_TOKENS
        timeout = timeout if timeout is not None else OLLAMA_TIMEOUT
        
        # Ollama is synchronous, but we wrap it to match the async interface
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            _call_ollama,
            prompt,
            temperature,
            max_tokens,
            system_prompt,
            timeout,
            metadata
        )


# =============================================================================
# SPECIALIZED LLM FUNCTIONS FOR COGNITIVE LAYERS
# =============================================================================

async def call_perception_llm(user_input: str, context: Optional[Dict[str, Any]] = None) -> LLMResponse:
    """
    Specialized LLM call for perception layer with intent extraction.
    
    Args:
        user_input: Raw user query
        context: Additional context for perception
        
    Returns:
        LLM response for intent and entity extraction
    """
    perception_prompt = f"""
PERCEPTION TASK: Extract intent and entities from user input.

USER INPUT: {user_input}

CONTEXT: {json.dumps(context) if context else "None"}

Analyze the user input and extract:
1. Primary intent (solve_math, create_presentation, send_email, multi_task, etc.)
2. Secondary intents (if multiple tasks)
3. Entities (equations, email addresses, topics, etc.)
4. Task types required for execution

Respond with a JSON object containing:
{{
    "primary_intent": "intent_type",
    "secondary_intents": ["intent1", "intent2"],
    "entities": [
        {{"name": "entity_name", "value": "entity_value", "confidence": 0.95}}
    ],
    "task_types": ["task1", "task2"],
    "confidence": 0.90,
    "reasoning": "explanation of analysis"
}}
"""
    
    return await call_llm(
        prompt=perception_prompt,
        temperature=0.0,  # Use deterministic settings for perception
        metadata={"layer": "perception", "input_length": len(user_input)}
    )


async def call_decision_llm(perception_output: str, user_preferences: str, available_tools: List[str]) -> LLMResponse:
    """
    Specialized LLM call for decision layer with action planning.
    
    Args:
        perception_output: JSON output from perception layer
        user_preferences: User preferences as JSON string
        available_tools: List of available MCP tools
        
    Returns:
        LLM response for action plan generation
    """
    decision_prompt = f"""
DECISION TASK: Create action plan from perception output.

PERCEPTION OUTPUT: {perception_output}

USER PREFERENCES: {user_preferences}

AVAILABLE TOOLS: {', '.join(available_tools)}

Create a detailed action plan with the following JSON structure:
{{
    "tasks": [
        {{
            "tool_name": "tool_name",
            "arguments": {{"param": "value"}},
            "depends_on": [0, 1],
            "timeout_seconds": 60,
            "critical": false
        }}
    ],
    "execution_strategy": "sequential",
    "estimated_duration_seconds": 120,
    "plan_reasoning": "explanation of plan"
}}

Ensure tasks are ordered correctly with proper dependencies.
"""
    
    return await call_llm(
        prompt=decision_prompt,
        temperature=0.1,  # Slightly creative for planning
        metadata={"layer": "decision", "available_tools": len(available_tools)}
    )


async def call_verification_llm(tool_name: str, arguments: Dict[str, Any], result: Any) -> LLMResponse:
    """
    Specialized LLM call for verifying tool execution results.
    
    Args:
        tool_name: Name of executed tool
        arguments: Arguments passed to tool
        result: Result returned by tool
        
    Returns:
        LLM response indicating if result is valid
    """
    verification_prompt = f"""
VERIFICATION TASK: Validate tool execution result.

TOOL: {tool_name}
ARGUMENTS: {json.dumps(arguments)}
RESULT: {str(result)[:1000]}  # Truncate for safety

Analyze if the tool execution was successful and the result is valid.

Respond with JSON:
{{
    "success": true/false,
    "confidence": 0.95,
    "reasoning": "explanation",
    "issues": ["issue1", "issue2"] or []
}}
"""
    
    return await call_llm(
        prompt=verification_prompt,
        temperature=0.0,
        metadata={"layer": "action_verification", "tool": tool_name}
    )


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def get_current_provider() -> str:
    """Get the currently configured LLM provider."""
    return LLM_PROVIDER


def get_provider_config() -> Dict[str, Any]:
    """Get configuration for current provider."""
    if LLM_PROVIDER == "gemini":
        return {
            "provider": "gemini",
            "model": GEMINI_MODEL,
            "temperature": GEMINI_TEMPERATURE,
            "max_tokens": GEMINI_MAX_TOKENS,
            "api_key_configured": bool(GEMINI_API_KEY)
        }
    else:  # ollama
        return {
            "provider": "ollama",
            "model": OLLAMA_MODEL,
            "temperature": OLLAMA_TEMPERATURE,
            "max_tokens": OLLAMA_MAX_TOKENS,
            "url": OLLAMA_URL,
            "timeout": OLLAMA_TIMEOUT
        }


async def test_llm_connection() -> bool:
    """
    Test if the LLM backend is accessible and working.
    
    Returns:
        True if connection successful, False otherwise
    """
    try:
        response = await call_llm(
            prompt="Respond with exactly: 'CONNECTION_TEST_SUCCESS'",
            timeout=30,
            metadata={"test": "connection"}
        )
        
        return "CONNECTION_TEST_SUCCESS" in response.text
        
    except Exception as e:
        logger.error(f"LLM connection test failed: {e}")
        return False


# =============================================================================
# EXPORT MAIN FUNCTIONS
# =============================================================================

__all__ = [
    'call_llm',
    'call_perception_llm',
    'call_decision_llm', 
    'call_verification_llm',
    'load_system_prompt',
    'reload_system_prompt',
    'get_current_provider',
    'get_provider_config',
    'test_llm_connection'
]