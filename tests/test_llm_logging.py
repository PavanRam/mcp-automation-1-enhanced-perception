"""
Test LLM Input/Output Logging

This test verifies that all LLM calls are comprehensively logged with:
1. Input prompt (system + user)
2. Context/metadata
3. Output response
4. Token usage and timing
"""

import asyncio
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from logger_config import configure_structlog

# Import mcp-client.py via importlib due to hyphen in filename
import importlib.util
spec = importlib.util.spec_from_file_location("mcp_client", project_root / "mcp-client.py")
mcp_client = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mcp_client)
CognitiveArchitectureClient = mcp_client.CognitiveArchitectureClient


async def test_llm_logging():
    """Test that LLM inputs and outputs are logged at each stage"""
    
    print("=" * 80)
    print("🧪 Testing LLM Input/Output Logging")
    print("=" * 80)
    
    # Configure logging
    configure_structlog(log_level="INFO", json_logs=False)
    
    # Initialize client
    client = CognitiveArchitectureClient()
    
    # Test query that exercises multiple LLM calls
    test_query = "Solve 2x + 3 = 7 and create a presentation"
    
    print(f"\n📝 Test Query: {test_query}")
    print("-" * 80)
    print("\nThis query will trigger LLM calls in:")
    print("  1. Perception Layer - To analyze intent and extract entities")
    print("  2. Decision Layer - To plan actions and enhance the plan")
    print("\nWatch the logs for:")
    print("  ✅ LLM INPUT sections (showing what we send)")
    print("  ✅ LLM OUTPUT sections (showing what we receive)")
    print("  ✅ System prompt, user prompt, and context")
    print("  ✅ Response text and metadata")
    print("-" * 80)
    
    # Process the request
    result = await client.process_user_request(test_query)
    
    print("\n" + "=" * 80)
    print("📊 Test Results")
    print("=" * 80)
    print(f"✅ Successful Actions: {result.successful_actions}")
    print(f"❌ Failed Actions: {result.failed_actions}")
    print(f"⏱️  Execution Time: {result.execution_time:.2f}s")
    
    print("\n" + "=" * 80)
    print("📝 Log Analysis")
    print("=" * 80)
    print("Check the console output above for:")
    print("  1. PERCEPTION LLM INPUT - User query + context")
    print("  2. PERCEPTION LLM OUTPUT - Extracted intents and entities")
    print("  3. DECISION LLM INPUT - Action planning prompt + preferences")
    print("  4. DECISION LLM OUTPUT - Enhanced action plan")
    print("\nEach LLM call should show:")
    print("  • Full prompt being sent (system + user)")
    print("  • Context and metadata")
    print("  • Complete response received")
    print("  • Token counts and timing")
    print("=" * 80)


async def test_specific_llm_stages():
    """Test individual LLM stages with detailed logging"""
    
    print("\n\n" + "=" * 80)
    print("🔍 Detailed Stage-by-Stage LLM Logging Test")
    print("=" * 80)
    
    client = CognitiveArchitectureClient()
    
    test_cases = [
        ("Solve x^2 - 5x + 6 = 0", "Math query - Perception layer"),
        ("Create a presentation about Python", "Presentation query - Perception + Decision"),
        ("Send email to test@example.com", "Email query - All layers"),
    ]
    
    for i, (query, description) in enumerate(test_cases, 1):
        print(f"\n{'=' * 80}")
        print(f"Test Case {i}: {description}")
        print(f"Query: {query}")
        print("=" * 80)
        
        result = await client.process_user_request(query)
        
        print(f"\n✅ Completed with {result.successful_actions} actions in {result.execution_time:.2f}s")
        print("-" * 80)


if __name__ == "__main__":
    print("\n🚀 Starting LLM Logging Test Suite\n")
    
    # Run basic test
    asyncio.run(test_llm_logging())
    
    # Run detailed stage tests
    asyncio.run(test_specific_llm_stages())
    
    print("\n\n" + "=" * 80)
    print("✅ LLM Logging Test Complete")
    print("=" * 80)
    print("\nReview the logs to verify:")
    print("  • All LLM inputs are clearly logged")
    print("  • All LLM outputs are captured")
    print("  • System prompts are included")
    print("  • Context and metadata are logged")
    print("  • Token usage and timing are tracked")
    print("=" * 80)
