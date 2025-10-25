"""
Decision Layer - Strategic planning and action decision making
"""
import asyncio
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

import sys
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from models import PerceptionOutput, IntentType
from llm_client import call_decision_llm
from logger import get_logger

logger = get_logger('cognitive.decision')

@dataclass
class Action:
    """Individual action to be executed"""
    action_type: str
    tool_name: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 1
    depends_on: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass 
class ActionPlan:
    """Complete execution plan with ordered actions"""
    actions: List[Action] = field(default_factory=list)
    execution_order: List[int] = field(default_factory=list)
    estimated_duration: float = 0.0
    confidence: float = 0.0
    reasoning: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

class DecisionError(Exception):
    """Decision layer specific errors"""
    pass

class DecisionLayer:
    """
    Converts perception outputs into concrete, executable action plans.
    Uses LLM-based reasoning to determine optimal tool usage and sequencing.
    """
    
    def __init__(self):
        logger.info("Decision layer initialized")
        self._action_templates = {
            IntentType.SOLVE_MATH: self._plan_math_solving,
            IntentType.CREATE_PRESENTATION: self._plan_presentation_creation,
            IntentType.SEND_EMAIL: self._plan_email_sending,
            IntentType.MULTI_TASK: self._plan_multi_task,
            IntentType.UNKNOWN: self._plan_fallback
        }

    async def decide(self, 
                    perception_output: PerceptionOutput, 
                    user_preferences: Dict[str, Any],
                    session_context: Optional[Dict[str, Any]] = None) -> ActionPlan:
        """
        Generate an executable action plan based on perception and user preferences.
        
        Args:
            perception_output: Results from perception layer
            user_preferences: User configuration and preferences
            session_context: Current session state and context
            
        Returns:
            ActionPlan with ordered, executable actions
        """
        logger.info("Starting decide")
        logger.info(f"Processing intent: {perception_output.primary_intent}")
        
        try:
            # Get template-based plan
            template_planner = self._action_templates.get(
                perception_output.primary_intent, 
                self._plan_fallback
            )
            
            base_plan = await template_planner(
                perception_output, 
                user_preferences, 
                session_context or {}
            )
            
            # Enhance with LLM reasoning if needed
            if perception_output.primary_intent in [IntentType.MULTI_TASK, IntentType.UNKNOWN]:
                enhanced_plan = await self._enhance_with_llm(
                    base_plan, 
                    perception_output, 
                    user_preferences
                )
                logger.info("decide completed with LLM enhancement")
                return enhanced_plan
            
            logger.info("decide completed")
            return base_plan
            
        except Exception as e:
            logger.error(f"Error in decide: {str(e)}")
            return ActionPlan(
                actions=[Action(
                    action_type="error_response",
                    tool_name="system",
                    parameters={"error": str(e)},
                    metadata={"error_type": "decision_failure"}
                )],
                confidence=0.1,
                reasoning=f"Decision failed: {str(e)}"
            )

    async def _plan_math_solving(self, 
                               perception: PerceptionOutput, 
                               preferences: Dict[str, Any],
                               context: Dict[str, Any]) -> ActionPlan:
        """Plan math problem solving actions"""
        actions = []
        
        # Extract equation from entities
        equation = None
        for entity in perception.entities:
            if entity.name == "equation" or "equation" in entity.name.lower():
                equation = entity.value
                break
            elif isinstance(entity.value, str) and any(op in entity.value for op in ["=", "+", "-", "*", "/", "^"]):
                equation = entity.value
                break
        
        # Normalize equation for SymPy parsing (add explicit multiplication)
        if equation and isinstance(equation, str):
            import re
            # Normalize implicit multiplication: 2x -> 2*x, 3y -> 3*y, etc.
            equation = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', equation)
            equation = re.sub(r'(\))([a-zA-Z])', r'\1*\2', equation)
            equation = re.sub(r'([a-zA-Z])(\()', r'\1*\2', equation)
        
        if equation:
            actions.append(Action(
                action_type="solve_equation",
                tool_name="math_agent",
                parameters={
                    "equation": equation,
                    "precision": preferences.get("math_precision", 6),
                    "show_steps": preferences.get("show_math_steps", True)
                },
                priority=1,
                metadata={"equation": equation}
            ))
        
        return ActionPlan(
            actions=actions,
            execution_order=list(range(len(actions))),
            estimated_duration=2.0,
            confidence=0.9,
            reasoning="Direct math solving with user precision preferences"
        )

    async def _plan_presentation_creation(self, 
                                        perception: PerceptionOutput,
                                        preferences: Dict[str, Any], 
                                        context: Dict[str, Any]) -> ActionPlan:
        """Plan presentation creation actions"""
        
        # Extract topic and equation from entities
        topic = "General Topic"
        equation_text = None
        
        for entity in perception.entities:
            if entity.name == "equations" or "equation" in entity.name.lower():
                # If there's an equation, use it as the topic
                if isinstance(entity.value, list) and len(entity.value) > 0:
                    equation_text = entity.value[0]
                elif isinstance(entity.value, str):
                    equation_text = entity.value
                topic = equation_text
            elif entity.name == "topic" or "topic" in entity.name.lower():
                topic = entity.value
                break
            elif isinstance(entity.value, str) and len(entity.value) > 3:  # Avoid short words
                if not equation_text:  # Only use as fallback if no equation found
                    topic = entity.value
        
        # Check if there's a math solution in the session artifacts
        math_solution = context.get("last_math_solution", None)
        
        # Build content based on available information
        if math_solution:
            # Extract solution from the output
            content = f"Problem: {topic}\n\nSolution:\n{math_solution}"
        elif equation_text:
            content = f"Equation: {equation_text}\n\nThis presentation covers the mathematical analysis."
        else:
            content = f"An overview of {topic}"
        
        # Get slide count from preferences
        slide_count = preferences.get("slide_count", 5)
        
        # Build multi-step presentation workflow
        actions = []
        
        # Step 1: Open PowerPoint
        actions.append(Action(
            action_type="open_powerpoint",
            tool_name="powerpoint",
            parameters={
                "title": topic,
                "subtitle": f"Created by AI Assistant"
            },
            priority=1,
            metadata={"step": "open", "topic": topic}
        ))
        
        # Step 2: Add title slide with content (including solution if available)
        actions.append(Action(
            action_type="add_slide_content",
            tool_name="powerpoint",
            parameters={
                "slide_number": 1,
                "title": topic,
                "content": content,
                "font_name": preferences.get("powerpoint_font_family", "Arial"),
                "font_size": preferences.get("powerpoint_font_size", 24),
                "background_color": preferences.get("powerpoint_background_color", "#FFFFFF")
            },
            priority=2,
            depends_on=["open_powerpoint"],
            metadata={"step": "content", "slide": 1}
        ))
        
        # Step 3: Save presentation
        actions.append(Action(
            action_type="save_presentation",
            tool_name="powerpoint",
            parameters={
                "filename": "math_presentation.pptx"
            },
            priority=3,
            depends_on=["add_slide_content"],
            metadata={"step": "save"}
        ))
        
        # Step 4: Close PowerPoint to release the file
        actions.append(Action(
            action_type="close_powerpoint",
            tool_name="powerpoint",
            parameters={
                "save": False  # Already saved in previous step
            },
            priority=4,
            depends_on=["save_presentation"],
            metadata={"step": "close"}
        ))
        
        return ActionPlan(
            actions=actions,
            execution_order=[0, 1, 2],
            estimated_duration=5.0,
            confidence=0.85,
            reasoning=f"Creating presentation about {topic} with {slide_count} slides using user style preferences"
        )

    async def _plan_email_sending(self, 
                                perception: PerceptionOutput,
                                preferences: Dict[str, Any],
                                context: Dict[str, Any]) -> ActionPlan:
        """Plan email sending actions"""
        
        # Extract email and content from entities
        email_address = None
        content_ref = None
        email_body = None
        email_subject = None
        attachment_requested = False
        attachment_type = None
        
        # First pass: Look for actual email addresses with @ symbol (highest priority)
        for entity in perception.entities:
            if isinstance(entity.value, str) and "@" in entity.value:
                # Validate it looks like an email
                import re
                email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
                if re.search(email_pattern, str(entity.value)):
                    email_address = str(entity.value).strip()
                    logger.info(f"Found email address from @ symbol: {email_address}")
                    break
        
        # Second pass: Extract other entities
        for entity in perception.entities:
            if email_address is None and entity.name == "email_address":
                email_address = str(entity.value).strip()
                logger.info(f"Found email address from entity name: {email_address}")
            elif entity.name == "content_reference" or "solution" in str(entity.value).lower() or "result" in str(entity.value).lower():
                content_ref = entity.value
            elif entity.name == "message" or entity.name == "email_body" or entity.name == "body":
                email_body = str(entity.value).strip()
                logger.info(f"Found email body: {email_body[:50]}")
            elif entity.name == "subject" or entity.name == "email_subject":
                email_subject = str(entity.value).strip()
                logger.info(f"Found email subject: {email_subject}")
            elif entity.name == "attachment_requested":
                # Convert string boolean to actual boolean
                if isinstance(entity.value, bool):
                    attachment_requested = entity.value
                else:
                    attachment_requested = str(entity.value).lower() in ('true', '1', 'yes')
                logger.info(f"Attachment requested: {attachment_requested}")
            elif entity.name == "attachment_type":
                attachment_type = str(entity.value).strip()
                logger.info(f"Attachment type: {attachment_type}")
        
        if not email_address:
            return ActionPlan(
                actions=[],
                confidence=0.2,
                reasoning="No email address found in user input"
            )
        
        actions = []
        
        # If referencing previous results, get them first
        if content_ref and "solution" in content_ref.lower():
            actions.append(Action(
                action_type="get_previous_result",
                tool_name="session_manager", 
                parameters={"result_type": "math_solution"},
                priority=1,
                metadata={"content_reference": content_ref}
            ))
        
        actions.append(Action(
            action_type="send_email",
            tool_name="gmail_agent",
            parameters={
                "recipient_id": email_address,
                "subject": email_subject if email_subject else ("Math Solution" if content_ref else "Information from AI Assistant"),
                "message": self._compose_email_message(email_body, attachment_requested, preferences),
                "attachment_requested": attachment_requested  # Pass flag to multi-task planner
            },
            priority=2,
            depends_on=["get_previous_result"] if content_ref else [],
            metadata={
                "recipient": email_address,
                "has_custom_body": bool(email_body),
                "attachment_requested": attachment_requested
            }
        ))
        
        return ActionPlan(
            actions=actions,
            execution_order=list(range(len(actions))),
            estimated_duration=3.0,
            confidence=0.8,
            reasoning=f"Sending email to {email_address} with user signature preferences"
        )
    
    def _compose_email_message(self, custom_body: Optional[str], has_attachment: bool, preferences: Dict[str, Any]) -> str:
        """
        Compose email message with custom body and signature.
        
        Args:
            custom_body: User-provided email body text
            has_attachment: Whether email will have attachment
            preferences: User preferences including signature
            
        Returns:
            Complete email message with body and signature
        """
        signature = preferences.get("email_signature", "Best regards,\nAI Assistant")
        
        if custom_body:
            # Use custom body and append signature
            message = f"{custom_body}\n\n{signature}"
        elif has_attachment:
            # Default message for attachments
            message = f"Please find the attached file.\n\n{signature}"
        else:
            # Just signature
            message = signature
        
        logger.info(f"Composed email message: {message[:100]}")
        return message

    async def _plan_multi_task(self,
                             perception: PerceptionOutput,
                             preferences: Dict[str, Any],
                             context: Dict[str, Any]) -> ActionPlan:
        """Plan complex multi-task workflows"""
        
        # Analyze individual tasks within the multi-task using secondary intents
        sub_plans = []
        
        # Use secondary intents if available, otherwise use task_types
        intents_to_process = perception.secondary_intents if perception.secondary_intents else []
        
        # Map task_types to intents if no secondary intents
        if not intents_to_process:
            from models import TaskType
            task_intent_map = {
                TaskType.SOLVE_EQUATION: IntentType.SOLVE_MATH,
                TaskType.CREATE_SLIDE: IntentType.CREATE_PRESENTATION,
                TaskType.SEND_EMAIL_SIMPLE: IntentType.SEND_EMAIL,
                TaskType.SEND_EMAIL_ATTACHMENT: IntentType.SEND_EMAIL
            }
            intents_to_process = [task_intent_map.get(task, IntentType.UNKNOWN) for task in perception.task_types]
        
        for intent in intents_to_process:
            if intent == IntentType.SOLVE_MATH:
                plan = await self._plan_math_solving(perception, preferences, context)
                sub_plans.append(plan)
            elif intent == IntentType.CREATE_PRESENTATION:
                plan = await self._plan_presentation_creation(perception, preferences, context)
                sub_plans.append(plan)
            elif intent == IntentType.SEND_EMAIL:
                plan = await self._plan_email_sending(perception, preferences, context)
                sub_plans.append(plan)
        
        # Combine and sequence actions
        all_actions = []
        current_priority = 1
        has_presentation = False
        
        for plan in sub_plans:
            for action in plan.actions:
                action.priority = current_priority
                all_actions.append(action)
                # Track if we created a presentation
                if action.action_type == "save_presentation":
                    has_presentation = True
            current_priority += 1
        
        # If we have both a presentation and an email that requested attachment, link them
        if has_presentation:
            logger.info(f"Presentation detected in workflow. Checking email actions for attachment requests...")
            for action in all_actions:
                if action.action_type == "send_email":
                    # Check if user explicitly requested attachment
                    attachment_requested = action.parameters.get("attachment_requested", False)
                    logger.info(f"Email action found. attachment_requested={attachment_requested}, metadata={action.metadata}")
                    
                    if attachment_requested:
                        # Mark that this email should use presentation from session artifacts
                        action.parameters["use_presentation_attachment"] = True
                        action.depends_on = action.depends_on or []
                        if "save_presentation" not in action.depends_on:
                            action.depends_on.append("save_presentation")
                        if "close_powerpoint" not in action.depends_on:
                            action.depends_on.append("close_powerpoint")
                        logger.info(f"✅ Email action configured to use presentation attachment. Dependencies: {action.depends_on}")
                    else:
                        logger.info(f"⚠️ Email action will NOT include attachment (attachment_requested=False)")
                    
                    # Remove the flag parameter
                    action.parameters.pop("attachment_requested", None)
        else:
            logger.info("No presentation detected in workflow - no attachments will be added")
        
        return ActionPlan(
            actions=all_actions,
            execution_order=list(range(len(all_actions))),
            estimated_duration=sum(plan.estimated_duration for plan in sub_plans),
            confidence=min(plan.confidence for plan in sub_plans) if sub_plans else 0.5,
            reasoning="Multi-task workflow with sequential execution"
        )

    async def _plan_fallback(self, 
                           perception: PerceptionOutput,
                           preferences: Dict[str, Any],
                           context: Dict[str, Any]) -> ActionPlan:
        """Fallback planning for unknown intents"""
        
        actions = [
            Action(
                action_type="clarify_intent",
                tool_name="conversation_manager",
                parameters={
                    "user_input": f"Intent: {perception.primary_intent}",
                    "entities": [f"{e.name}: {e.value}" for e in perception.entities],
                    "confidence": perception.confidence,
                    "clarification_needed": perception.requires_clarification
                },
                priority=1,
                metadata={"fallback_reason": "unknown_intent"}
            )
        ]
        
        return ActionPlan(
            actions=actions,
            execution_order=[0],
            estimated_duration=1.0,
            confidence=0.3,
            reasoning="Unknown intent - requesting clarification"
        )

    async def _enhance_with_llm(self, 
                              base_plan: ActionPlan,
                              perception: PerceptionOutput,
                              preferences: Dict[str, Any]) -> ActionPlan:
        """Use LLM to enhance complex action plans"""
        
        try:
            enhancement_prompt = f"""
            Primary intent: {perception.primary_intent}
            Secondary intents: {perception.secondary_intents}
            Current action plan: {len(base_plan.actions)} actions
            User preferences: {list(preferences.keys())}
            
            Analyze and suggest improvements to the action plan.
            Focus on: action sequencing, parameter optimization, missing steps.
            """
            
            # Convert data to strings for LLM call
            perception_str = f"Primary: {perception.primary_intent}, Secondary: {perception.secondary_intents}"
            preferences_str = str(preferences)
            available_tools = ["math_agent", "presentation_creator", "gmail_agent"]
            
            # Log what we're sending to LLM
            logger.info(f"Decision Layer - LLM Input:")
            logger.info(f"  Enhancement Prompt: {enhancement_prompt}")
            logger.info(f"  Perception: {perception_str}")
            logger.info(f"  Preferences: {list(preferences.keys())}")
            logger.info(f"  Available Tools: {available_tools}")
            logger.info(f"  Base Plan: {len(base_plan.actions)} actions")
            
            llm_response = await call_decision_llm(
                enhancement_prompt,
                preferences_str,
                available_tools
            )
            
            # Parse enhancement suggestions (simplified for now)
            response_text = llm_response.content if hasattr(llm_response, 'content') else str(llm_response)
            
            # Log what we received from LLM
            logger.info(f"Decision Layer - LLM Output:")
            logger.info(f"  Response Length: {len(response_text)} chars")
            logger.info(f"  Response Preview: {response_text[:500]}")
            
            if "confidence" in response_text.lower():
                base_plan.confidence = min(base_plan.confidence + 0.1, 1.0)
            
            if "reasoning" in response_text.lower():
                base_plan.reasoning += f" | LLM Enhancement: {response_text[:100]}..."
            
            return base_plan
            
        except Exception as e:
            logger.warning(f"LLM enhancement failed: {str(e)}")
            return base_plan

__all__ = ['DecisionLayer', 'DecisionError', 'Action', 'ActionPlan']