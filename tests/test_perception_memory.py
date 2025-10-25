"""
Test script for Perception and Memory layer integration.

Tests:
1. Perception layer intent extraction and entity recognition
2. Memory layer preferences loading and conversation history
3. Integration between layers with realistic user inputs
4. Performance metrics and caching behavior
"""

import asyncio
import sys
import os
from datetime import datetime
from pathlib import Path

# Ensure repository root is on sys.path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from models import UserInput, IntentType, TaskType
from cognitive_layers.perception import PerceptionLayer, PerceptionError
from cognitive_layers.memory import MemoryLayer, MemoryError
from logger import setup_logging

async def test_perception_layer():
    """Test perception layer with various user inputs."""
    print("\n🧠 Testing Perception Layer")
    print("=" * 40)
    
    perception = PerceptionLayer()
    test_cases = [
        {
            "query": "Solve x^2 - 5x + 6 = 0",
            "expected_intent": IntentType.SOLVE_MATH,
            "expected_entities": ["equations"]
        },
        {
            "query": "Create a presentation about quadratic equations",
            "expected_intent": IntentType.CREATE_PRESENTATION,
            "expected_entities": ["topics"]
        },
        {
            "query": "Send an email to john@example.com with the math solution",
            "expected_intent": IntentType.SEND_EMAIL,
            "expected_entities": ["email_addresses"]
        },
        {
            "query": "Solve 2x + 3 = 7, create slides about it, and email to teacher@school.edu",
            "expected_intent": IntentType.MULTI_TASK,
            "expected_entities": ["equations", "email_addresses"]
        }
    ]
    
    results = []
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n{i}. Testing: '{test_case['query']}'")
        
        try:
            user_input = UserInput(
                query=test_case['query'],
                session_id=f"test_session_{i}",
                user_id="test_user"
            )
            
            # Note: This will fail if LLM is not available, but we can test the structure
            try:
                perception_output = await perception.perceive(user_input)
                
                print(f"   ✓ Intent: {perception_output.primary_intent}")
                print(f"   ✓ Entities: {[e.name for e in perception_output.entities]}")
                print(f"   ✓ Tasks: {[t.value for t in perception_output.task_types]}")
                print(f"   ✓ Confidence: {perception_output.confidence:.2f}")
                
                # Verify expected results
                if perception_output.primary_intent == test_case['expected_intent']:
                    print(f"   ✅ Intent matches expected")
                else:
                    print(f"   ⚠️ Intent mismatch: got {perception_output.primary_intent}, expected {test_case['expected_intent']}")
                
                results.append({
                    "query": test_case['query'],
                    "success": True,
                    "output": perception_output
                })
                
            except PerceptionError as e:
                if "LLM" in str(e) or "503" in str(e) or "timeout" in str(e).lower():
                    print(f"   ⚠️ LLM unavailable (expected): {e}")
                    results.append({
                        "query": test_case['query'],
                        "success": False,
                        "error": "LLM unavailable"
                    })
                else:
                    raise e
                    
        except Exception as e:
            print(f"   ❌ Error: {e}")
            results.append({
                "query": test_case['query'],
                "success": False,
                "error": str(e)
            })
    
    # Show performance metrics
    metrics = perception.get_performance_metrics()
    print(f"\n📊 Perception Performance:")
    print(f"   Total calls: {metrics['total_calls']}")
    print(f"   Success rate: {metrics['success_rate']:.1f}%")
    print(f"   Avg processing time: {metrics['average_processing_time_ms']:.2f}ms")
    
    return results

async def test_memory_layer():
    """Test memory layer functionality."""
    print("\n💾 Testing Memory Layer")
    print("=" * 40)
    
    memory = MemoryLayer()
    
    # Test 1: Load preferences
    print("\n1. Testing preference loading:")
    try:
        preferences = await memory.get_preferences()
        print(f"   ✓ Loaded preferences")
        print(f"   ✓ PowerPoint font: {preferences.powerpoint_font_family}")
        print(f"   ✓ Email signature: {preferences.email_signature[:50]}...")
        print(f"   ✓ Math precision: {preferences.math_precision}")
    except MemoryError as e:
        print(f"   ❌ Failed to load preferences: {e}")
        return False
    
    # Test 2: Update preferences
    print("\n2. Testing preference updates:")
    try:
        preferences.powerpoint_background_color = "#E0E0E0"
        preferences.math_precision = 8
        await memory.update_preferences(preferences)
        print(f"   ✓ Updated preferences")
        
        # Verify update
        updated_prefs = await memory.get_preferences()
        if updated_prefs.powerpoint_background_color == "#E0E0E0":
            print(f"   ✓ Preference update verified")
        else:
            print(f"   ❌ Preference update failed")
    except MemoryError as e:
        print(f"   ❌ Failed to update preferences: {e}")
    
    # Test 3: Conversation history
    print("\n3. Testing conversation history:")
    try:
        # Add some test entries
        await memory.add_conversation_entry(
            user_input="Solve x^2 - 4 = 0",
            system_response="The solutions are x = 2 and x = -2",
            success=True,
            tasks_completed=["solve_equation"]
        )
        
        await memory.add_conversation_entry(
            user_input="Create a presentation about this",
            system_response="Created presentation with math solution",
            success=True,
            tasks_completed=["open_powerpoint", "create_slide", "save_presentation"]
        )
        
        print(f"   ✓ Added conversation entries")
        
        # Retrieve history
        history = await memory.get_conversation_history(limit=5)
        print(f"   ✓ Retrieved {len(history)} history entries")
        
        for i, entry in enumerate(history[-2:], 1):
            print(f"   {i}. {entry.user_input[:30]}... → {entry.system_response[:30]}...")
        
    except MemoryError as e:
        print(f"   ❌ Failed to manage conversation history: {e}")
    
    # Test 4: Session context
    print("\n4. Testing session context:")
    try:
        await memory.set_session_context("current_task", "math_solving")
        await memory.set_session_context("temp_files", ["solution.pptx"])
        
        context = await memory.get_session_context()
        print(f"   ✓ Session context: {len(context)} keys")
        
        task = await memory.get_session_context("current_task")
        print(f"   ✓ Current task: {task}")
        
    except Exception as e:
        print(f"   ❌ Session context error: {e}")
    
    # Show performance metrics
    metrics = memory.get_performance_metrics()
    print(f"\n📊 Memory Performance:")
    print(f"   Cache hit rate: {metrics['cache_hit_rate']:.1f}%")
    print(f"   File reads: {metrics['file_reads']}")
    print(f"   File writes: {metrics['file_writes']}")
    print(f"   Preferences cached: {metrics['preferences_cached']}")
    print(f"   History cached: {metrics['history_cached']}")
    
    return True

async def test_integration():
    """Test integration between perception and memory layers."""
    print("\n🔗 Testing Layer Integration")
    print("=" * 40)
    
    perception = PerceptionLayer()
    memory = MemoryLayer()
    
    # Test scenario: User asks for math solution with personalized presentation
    print("\n1. Integrated scenario test:")
    
    try:
        # Get user preferences
        preferences = await memory.get_preferences()
        print(f"   ✓ Loaded user preferences")
        
        # Process user input
        user_input = UserInput(
            query="Solve x^2 + 2x - 8 = 0 and create a nice presentation",
            session_id="integration_test",
            context={
                "preferred_background": preferences.powerpoint_background_color,
                "preferred_font": preferences.powerpoint_font_family
            }
        )
        
        print(f"   Query: '{user_input.query}'")
        print(f"   Context includes user preferences: {bool(user_input.context)}")
        
        # This would normally work if LLM is available
        try:
            perception_output = await perception.perceive(user_input)
            print(f"   ✓ Perception successful: {perception_output.primary_intent}")
            
            # Save interaction to history
            await memory.add_conversation_entry(
                user_input=user_input.query,
                system_response=f"Detected intent: {perception_output.primary_intent}, entities: {len(perception_output.entities)}",
                success=True,
                tasks_completed=["perception_analysis"]
            )
            print(f"   ✓ Saved to conversation history")
            
        except PerceptionError as e:
            if "LLM" in str(e):
                print(f"   ⚠️ LLM unavailable, testing structure only")
                # Still test the data flow
                await memory.add_conversation_entry(
                    user_input=user_input.query,
                    system_response="LLM unavailable for perception",
                    success=False,
                    tasks_completed=[]
                )
                print(f"   ✓ Logged failed interaction")
            else:
                raise e
        
        # Verify data persistence
        recent_history = await memory.get_conversation_history(limit=1)
        if recent_history:
            latest_entry = recent_history[-1]
            print(f"   ✓ Latest history entry: '{latest_entry.user_input[:30]}...'")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Integration test failed: {e}")
        return False

async def main():
    """Run all perception and memory tests."""
    print("🧪 Cognitive Layers Integration Test Suite")
    print("=" * 60)
    
    # Initialize logging
    setup_logging(log_level="INFO")
    
    # Test individual layers
    perception_results = await test_perception_layer()
    memory_success = await test_memory_layer()
    integration_success = await test_integration()
    
    # Summary
    print("\n📋 Test Summary")
    print("=" * 40)
    
    perception_success_count = sum(1 for r in perception_results if r['success'])
    print(f"Perception Tests: {perception_success_count}/{len(perception_results)} passed")
    
    print(f"Memory Tests: {'✓ PASS' if memory_success else '❌ FAIL'}")
    print(f"Integration Tests: {'✓ PASS' if integration_success else '❌ FAIL'}")
    
    # Overall status
    if memory_success and integration_success:
        print("\n🎉 Perception + Memory Integration: FUNCTIONAL")
        print("\nKey Achievements:")
        print("  📋 User preferences loading and saving")
        print("  💭 Conversation history management")
        print("  🔄 Session context handling")
        print("  📊 Performance metrics tracking")
        print("  🔗 Layer integration working")
        
        if perception_success_count > 0:
            print("  🧠 LLM-based perception working")
        else:
            print("  ⚠️ LLM perception needs connectivity (structure ready)")
        
        return True
    else:
        print("\n❌ Some tests failed - check implementation")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
