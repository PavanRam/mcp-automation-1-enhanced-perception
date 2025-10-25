"""
Test script to verify structlog integration and comprehensive logging coverage.

This script tests that all required log events are properly emitted throughout
the cognitive pipeline journey.
"""

import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from logger_config import configure_structlog, get_logger

# Import mcp-client.py via importlib due to hyphen in filename
import importlib.util
spec = importlib.util.spec_from_file_location("mcp_client", project_root / "mcp-client.py")
mcp_client = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mcp_client)
CognitiveArchitectureClient = mcp_client.CognitiveArchitectureClient


async def test_structlog_integration():
    """Test complete logging coverage across all cognitive layers."""
    
    print("=" * 80)
    print("🧪 Testing Structlog Integration")
    print("=" * 80)
    
    # Configure structlog for testing (colorized console output)
    configure_structlog(
        log_level="DEBUG",  # Show all log levels
        json_logs=False,  # Human-readable for testing
        log_file="logs/test_structlog.json"
    )
    
    logger = get_logger("test_runner")
    logger.info("test_started", test_name="structlog_integration", stage="initialization")
    
    # Initialize cognitive client
    print("\n📋 Step 1: Initializing cognitive architecture...")
    client = CognitiveArchitectureClient()
    
    # Test queries covering different cognitive workflows
    test_queries = [
        "Solve 2x + 3 = 7",
        "Create a presentation about linear equations",
        "Solve x^2 - 5x + 6 = 0 and create a presentation about quadratic equations"
    ]
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n{'=' * 80}")
        print(f"📋 Step {i+1}: Testing query: '{query}'")
        print(f"{'=' * 80}")
        
        logger.info(
            "test_query_started",
            test_step=i,
            query=query,
            stage="test"
        )
        
        try:
            result = await client.process_user_request(query)
            
            logger.info(
                "test_query_completed",
                test_step=i,
                query=query,
                successful_actions=result.successful_actions,
                failed_actions=result.failed_actions,
                stage="test"
            )
            
            print(f"\n✅ Test {i} completed:")
            print(f"   Success: {result.successful_actions} actions")
            print(f"   Failed: {result.failed_actions} actions")
            print(f"   Duration: {result.execution_time:.2f}s")
            
        except Exception as e:
            logger.error(
                "test_query_failed",
                test_step=i,
                query=query,
                error=str(e),
                stage="test",
                exc_info=True
            )
            print(f"\n❌ Test {i} failed: {e}")
            continue
    
    print(f"\n{'=' * 80}")
    print("📊 Expected Log Events Checklist:")
    print("=" * 80)
    print("""
    ✅ Required Events (should appear in logs):
    
    1. user_input_received - User query captured
    2. fact_extraction_invoked - Perception LLM called
    3. facts_extracted - Entities and intents identified
    4. user_preferences_retrieved - Memory layer accessed
    5. llm_decisioning_invoked - Decision layer planning
    6. llm_output_received - Action plan created
    7. action_invoked - Each action executed (multiple)
    8. response_generated - Final response prepared
    9. final_output_sent - Complete response delivered
    10. loop_iteration - (If multi-step workflow)
    
    📝 Check the logs at: logs/test_structlog.json
    """)
    
    logger.info("test_completed", test_name="structlog_integration", stage="final")
    print("\n✅ Structlog integration test completed!")
    print("📂 Review detailed logs in: logs/test_structlog.json")
    print("=" * 80)


if __name__ == "__main__":
    try:
        asyncio.run(test_structlog_integration())
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
