"""
Quick test to demonstrate enhanced LLM input/output logging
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


async def main():
    """Run a single query and show LLM logging"""
    
    print("\n" + "=" * 80)
    print("🔍 LLM Input/Output Logging Demo")
    print("=" * 80)
    
    # Configure logging
    configure_structlog(log_level="INFO", json_logs=False)
    
    # Initialize client
    client = CognitiveArchitectureClient()
    
    # Your query
    query = "Solve 2x + 3 = 7, create a presentation about linear equations, and email the results to pavan.ramesh19@outlook.com"
    
    print(f"\n📝 Query: {query}")
    print("\n" + "=" * 80)
    print("Watch for these log sections:")
    print("=" * 80)
    print("1. ═══ LLM INPUT ═══")
    print("   • System Prompt Preview")
    print("   • User Prompt (your query)")
    print("   • Context provided")
    print()
    print("2. ═══ LLM OUTPUT ═══")
    print("   • Response text")
    print("   • Token usage")
    print()
    print("3. Perception Layer logs:")
    print("   • llm_input_prepared")
    print("   • llm_output_received")
    print()
    print("4. Decision Layer logs:")
    print("   • Decision Layer - LLM Input")
    print("   • Decision Layer - LLM Output")
    print("=" * 80)
    print()
    
    # Process the request
    result = await client.process_user_request(query)
    
    print("\n" + "=" * 80)
    print("✅ Processing Complete")
    print("=" * 80)
    print(f"Successful Actions: {result.successful_actions}")
    print(f"Failed Actions: {result.failed_actions}")
    print(f"Execution Time: {result.execution_time:.2f}s")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
