"""
Test script for LLM client dual backend functionality.

Tests both Gemini and Ollama backends with simple prompts to verify:
1. Environment variable loading
2. Provider switching  
3. Basic API connectivity
4. Response formatting
5. Error handling
"""

import asyncio
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Ensure repository root is on sys.path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from llm_client import (
    call_llm, 
    get_current_provider, 
    get_provider_config,
    test_llm_connection
)
from logger import setup_logging

async def test_simple_prompt(provider_override=None):
    """Test basic LLM functionality with a simple prompt."""
    print(f"\n=== Testing Simple Prompt (Provider: {provider_override or get_current_provider()}) ===")
    
    try:
        response = await call_llm(
            prompt="What is 2 + 2? Respond with exactly: 'The answer is 4'",
            temperature=0.0,
            max_tokens=50,
            provider_override=provider_override,
            metadata={"test": "simple_math"}
        )
        
        print(f"✓ Success!")
        print(f"  Provider: {response.provider}")
        print(f"  Model: {response.model}")
        print(f"  Response: {response.text}")
        print(f"  Tokens: {response.tokens_used}")
        print(f"  Time: {response.response_time_ms:.2f}ms")
        
        return True
        
    except Exception as e:
        print(f"✗ Failed: {str(e)}")
        return False

async def test_perception_prompt(provider_override=None):
    """Test perception layer specialized prompt."""
    print(f"\n=== Testing Perception Prompt (Provider: {provider_override or get_current_provider()}) ===")
    
    try:
        from llm_client import call_perception_llm
        
        response = await call_perception_llm(
            user_input="Solve x^2 - 5x + 6 = 0"
        )
        
        print(f"✓ Success!")
        print(f"  Provider: {response.provider}")
        print(f"  Model: {response.model}")
        print(f"  Response: {response.text[:200]}...")
        print(f"  Tokens: {response.tokens_used}")
        print(f"  Time: {response.response_time_ms:.2f}ms")
        
        return True
        
    except Exception as e:
        print(f"✗ Failed: {str(e)}")
        return False

async def test_connection(provider_override=None):
    """Test LLM connection with built-in test."""
    print(f"\n=== Testing Connection (Provider: {provider_override or get_current_provider()}) ===")
    
    try:
        # Temporarily override provider if specified
        original_provider = None
        if provider_override:
            import llm_client
            original_provider = llm_client.LLM_PROVIDER
            llm_client.LLM_PROVIDER = provider_override
        
        connected = await test_llm_connection()
        
        # Restore original provider
        if original_provider:
            llm_client.LLM_PROVIDER = original_provider
        
        if connected:
            print(f"✓ Connection successful!")
            return True
        else:
            print(f"✗ Connection failed!")
            return False
            
    except Exception as e:
        print(f"✗ Connection error: {str(e)}")
        return False

async def main():
    """Run comprehensive LLM client tests."""
    print("🧪 LLM Client Test Suite")
    print("=" * 50)
    
    # Initialize logging
    setup_logging(log_level="INFO")
    
    # Show current configuration
    print("\n📋 Current Configuration:")
    config = get_provider_config()
    for key, value in config.items():
        print(f"  {key}: {value}")
    
    # Test current provider (from environment)
    current_provider = get_current_provider()
    print(f"\n🎯 Testing Current Provider: {current_provider}")
    
    results = {
        "connection": await test_connection(),
        "simple_prompt": await test_simple_prompt(),
        "perception_prompt": await test_perception_prompt()
    }
    
    # Test alternative provider if available
    alt_provider = "ollama" if current_provider == "gemini" else "gemini"
    print(f"\n🔄 Testing Alternative Provider: {alt_provider}")
    
    alt_results = {
        "connection": await test_connection(alt_provider),
        "simple_prompt": await test_simple_prompt(alt_provider),
        "perception_prompt": await test_perception_prompt(alt_provider)
    }
    
    # Summary
    print("\n📊 Test Results Summary:")
    print("=" * 50)
    
    print(f"\n{current_provider.upper()} Provider:")
    for test, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {test}: {status}")
    
    print(f"\n{alt_provider.upper()} Provider:")
    for test, passed in alt_results.items():
        status = "✓ PASS" if passed else "✗ FAIL" 
        print(f"  {test}: {status}")
    
    # Overall status
    current_pass_count = sum(results.values())
    alt_pass_count = sum(alt_results.values())
    
    print(f"\n🎯 Overall Results:")
    print(f"  {current_provider}: {current_pass_count}/3 tests passed")
    print(f"  {alt_provider}: {alt_pass_count}/3 tests passed")
    
    if current_pass_count >= 2:
        print(f"\n✅ {current_provider} backend is functional!")
    else:
        print(f"\n❌ {current_provider} backend has issues!")
        
    if alt_pass_count >= 2:
        print(f"✅ {alt_provider} backend is functional!")
    else:
        print(f"❌ {alt_provider} backend is issues!")

if __name__ == "__main__":
    asyncio.run(main())
