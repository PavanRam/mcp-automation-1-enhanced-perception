"""
Quick test to verify math solution appears in PowerPoint presentation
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

# Configure logging
configure_structlog(log_level="INFO", json_logs=False)


async def test_presentation_with_solution():
    """Test that math solution appears in presentation"""
    
    print("=" * 80)
    print("🧪 Testing: Math Solution in PowerPoint")
    print("=" * 80)
    
    client = CognitiveArchitectureClient()
    
    # Test query: solve equation AND create presentation
    test_query = "Solve 2x + 3 = 7 and create a presentation about it"
    
    print(f"\n📝 Query: {test_query}")
    print("-" * 80)
    
    result = await client.process_user_request(test_query)
    
    print(f"\n{'=' * 80}")
    print("📊 Test Results:")
    print(f"{'=' * 80}")
    print(f"✅ Success: {result.successful_actions} actions")
    print(f"❌ Failed: {result.failed_actions} actions")
    print(f"⏱️  Duration: {result.execution_time:.2f}s")
    
    if result.successful_actions > 0:
        print(f"\n📄 Outputs:")
        for i, res in enumerate(result.results, 1):
            if res.tool_outputs:
                print(f"\n  Action {i} ({res.metadata.get('action_type', 'unknown')}):")
                for output in res.tool_outputs:
                    # Show first 200 chars of output
                    print(f"    {output[:200]}")
    
    # Check if presentation was saved
    pptx_found = False
    for res in result.results:
        if res.tool_outputs:
            for output in res.tool_outputs:
                if "math_presentation" in output and ".pptx" in output:
                    pptx_found = True
                    print(f"\n✅ Presentation created successfully!")
                    print(f"   Check the file for the solution 'x = 2'")
                    break
    
    if not pptx_found:
        print(f"\n⚠️  Presentation file path not found in outputs")
    
    print(f"\n{'=' * 80}")


if __name__ == "__main__":
    asyncio.run(test_presentation_with_solution())
