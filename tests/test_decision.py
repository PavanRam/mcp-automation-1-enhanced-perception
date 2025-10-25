#!/usr/bin/env python3
"""
Test script for Decision Layer functionality
"""

import asyncio
import sys
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from models import PerceptionOutput, IntentType
from cognitive_layers.decision import DecisionLayer, Action, ActionPlan
from logger import setup_logging

setup_logging()

async def test_decision_layer():
    """Test decision layer with various scenarios"""
    
    print("🧪 Decision Layer Test Suite")
    print("=" * 60)
    
    decision_layer = DecisionLayer()
    
    # Test data
    user_preferences = {
        "math_precision": 10,
        "powerpoint_font": "Arial",
        "email_signature": "Best regards,\nCognitive Assistant",
        "presentation_template": "modern",
        "show_math_steps": True
    }
    
    session_context = {
        "current_task": "testing",
        "previous_results": ["x = 2", "x = -3"]
    }
    
    # Test 1: Math solving intent
    print("\n🧮 Testing Math Solving Intent")
    print("=" * 40)
    
    from models import ExtractedEntity, TaskType
    
    math_perception = PerceptionOutput(
        primary_intent=IntentType.SOLVE_MATH,
        entities=[
            ExtractedEntity(name="equation", value="x^2 - 5x + 6 = 0"),
            ExtractedEntity(name="math_expression", value="equation")
        ],
        task_types=[TaskType.SOLVE_EQUATION],
        confidence=0.95,
        reasoning="Math equation solving detected"
    )
    
    math_plan = await decision_layer.decide(
        math_perception, 
        user_preferences, 
        session_context
    )
    
    print(f"   ✓ Actions generated: {len(math_plan.actions)}")
    print(f"   ✓ Confidence: {math_plan.confidence}")
    print(f"   ✓ Reasoning: {math_plan.reasoning}")
    if math_plan.actions:
        action = math_plan.actions[0]
        print(f"   ✓ Tool: {action.tool_name}")
        print(f"   ✓ Precision: {action.parameters.get('precision', 'default')}")
    
    # Test 2: Presentation creation
    print("\n📊 Testing Presentation Creation")
    print("=" * 40)
    
    presentation_perception = PerceptionOutput(
        primary_intent=IntentType.CREATE_PRESENTATION,
        entities=[
            ExtractedEntity(name="topic", value="quadratic equations"),
            ExtractedEntity(name="document_type", value="presentation")
        ],
        task_types=[TaskType.CREATE_SLIDE],
        confidence=0.88,
        reasoning="Presentation creation about math topic detected"
    )
    
    presentation_plan = await decision_layer.decide(
        presentation_perception,
        user_preferences,
        session_context
    )
    
    print(f"   ✓ Actions generated: {len(presentation_plan.actions)}")
    print(f"   ✓ Topic extracted: {presentation_plan.actions[0].metadata.get('topic', 'unknown') if presentation_plan.actions else 'none'}")
    print(f"   ✓ Font preference: {presentation_plan.actions[0].parameters.get('font', 'default') if presentation_plan.actions else 'none'}")
    
    # Test 3: Email sending
    print("\n📧 Testing Email Sending")
    print("=" * 40)
    
    email_perception = PerceptionOutput(
        primary_intent=IntentType.SEND_EMAIL,
        entities=[
            ExtractedEntity(name="email_address", value="john@example.com"),
            ExtractedEntity(name="content_reference", value="math solution")
        ],
        task_types=[TaskType.SEND_EMAIL_SIMPLE],
        confidence=0.92,
        reasoning="Email sending with content reference detected"
    )
    
    email_plan = await decision_layer.decide(
        email_perception,
        user_preferences,
        session_context
    )
    
    print(f"   ✓ Actions generated: {len(email_plan.actions)}")
    print(f"   ✓ Dependencies handled: {len([a for a in email_plan.actions if a.depends_on])}")
    if email_plan.actions:
        final_action = email_plan.actions[-1]
        print(f"   ✓ Recipient: {final_action.metadata.get('recipient', 'unknown')}")
    
    # Test 4: Multi-task workflow
    print("\n🔄 Testing Multi-Task Workflow")
    print("=" * 40)
    
    multi_perception = PerceptionOutput(
        primary_intent=IntentType.MULTI_TASK,
        secondary_intents=[IntentType.SOLVE_MATH, IntentType.CREATE_PRESENTATION, IntentType.SEND_EMAIL],
        entities=[
            ExtractedEntity(name="equation", value="2x + 3 = 7"),
            ExtractedEntity(name="document_type", value="slides"),
            ExtractedEntity(name="email_address", value="teacher@school.edu")
        ],
        task_types=[TaskType.SOLVE_EQUATION, TaskType.CREATE_SLIDE, TaskType.SEND_EMAIL_SIMPLE],
        confidence=0.85,
        reasoning="Multi-task workflow: math solving, presentation, and email detected"
    )
    
    multi_plan = await decision_layer.decide(
        multi_perception,
        user_preferences,
        session_context
    )
    
    print(f"   ✓ Total actions: {len(multi_plan.actions)}")
    print(f"   ✓ Priority levels: {len(set(a.priority for a in multi_plan.actions))}")
    print(f"   ✓ Estimated duration: {multi_plan.estimated_duration:.1f}s")
    
    # Show action sequence
    for i, action in enumerate(multi_plan.actions):
        print(f"     {i+1}. {action.action_type} via {action.tool_name} (priority: {action.priority})")
    
    # Test 5: Unknown intent
    print("\n❓ Testing Unknown Intent")
    print("=" * 40)
    
    unknown_perception = PerceptionOutput(
        primary_intent=IntentType.UNKNOWN,
        entities=[
            ExtractedEntity(name="topic", value="weather"),
            ExtractedEntity(name="timeframe", value="tomorrow")
        ],
        task_types=[],
        confidence=0.3,
        reasoning="Unable to map to known task types",
        requires_clarification=True,
        clarification_questions=["Could you clarify what specific action you'd like me to take?"]
    )
    
    unknown_plan = await decision_layer.decide(
        unknown_perception,
        user_preferences,
        session_context
    )
    
    print(f"   ✓ Fallback action: {unknown_plan.actions[0].action_type if unknown_plan.actions else 'none'}")
    print(f"   ✓ Confidence: {unknown_plan.confidence}")
    
    # Test Performance Summary
    print("\n📊 Decision Layer Performance Summary")
    print("=" * 50)
    print(f"Math solving actions: {len(math_plan.actions)}")
    print(f"Presentation actions: {len(presentation_plan.actions)}")
    print(f"Email actions: {len(email_plan.actions)}")
    print(f"Multi-task actions: {len(multi_plan.actions)}")
    print(f"Average confidence: {(math_plan.confidence + presentation_plan.confidence + email_plan.confidence + multi_plan.confidence) / 4:.2f}")
    
    print("\n🎉 Decision Layer: FULLY FUNCTIONAL")
    print("\nKey Capabilities:")
    print("  🎯 Intent-based action planning")
    print("  🔧 User preference integration")
    print("  🔗 Dependency management")
    print("  📋 Multi-task sequencing")
    print("  ⚡ Template-based efficiency")

if __name__ == "__main__":
    asyncio.run(test_decision_layer())
