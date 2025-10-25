"""
Perception Layer for Cognitive Architecture.

The perception layer is responsible for analyzing user input and extracting:
- Primary and secondary intents (what the user wants to do)
- Entities (mathematical expressions, email addresses, topics, etc.)
- Task types (specific MCP tools needed)
- Confidence levels and reasoning

Uses specialized LLM prompts to perform structured fact extraction.
"""

import json
import time
import uuid
from typing import Dict, Any, List, Optional
from datetime import datetime
import structlog

from models import (
    UserInput, 
    PerceptionOutput, 
    ExtractedEntity, 
    IntentType, 
    TaskType
)
from logger_config import get_logger, LogDuration
from llm_client import call_perception_llm


class PerceptionError(Exception):
    """Raised when perception layer cannot parse user input."""
    pass


class PerceptionLayer:
    """
    Cognitive layer responsible for understanding user intent and extracting entities.
    
    The perception layer acts as the entry point to the cognitive architecture,
    converting natural language input into structured data that subsequent
    layers can process.
    """
    
    def __init__(self, session_id: Optional[str] = None):
        """Initialize the perception layer."""
        self.session_id = session_id or str(uuid.uuid4())
        self.logger = get_logger('perception_layer')
        self.logger.info("layer_initialized", stage="initialization", component="perception_layer")
        
        # Performance tracking
        self._total_calls = 0
        self._successful_calls = 0
        self._total_processing_time = 0.0
        
    async def perceive(self, user_input: UserInput) -> PerceptionOutput:
        """
        Analyze user input and extract structured information.
        
        Args:
            user_input: Raw user input with query and context
            
        Returns:
            PerceptionOutput with extracted intents and entities
            
        Raises:
            PerceptionError: If input cannot be understood or parsed
        """
        # Create trace ID for this specific request
        trace_id = str(uuid.uuid4())
        
        # Bind session and trace context to logger
        logger = self.logger.bind(
            session_id=self.session_id,
            trace_id=trace_id,
            stage="user_input"
        )
        
        # Log user input received
        logger.info(
            "user_input_received",
            user_input=user_input.query[:200],  # Limit length for readability
            input_length=len(user_input.query),
            user_id=user_input.user_id,
            priority=user_input.priority
        )
        
        try:
            self._total_calls += 1
            
            # Prepare context for perception
            context = {
                "user_id": user_input.user_id,
                "session_id": user_input.session_id or self.session_id,
                "timestamp": user_input.timestamp.isoformat(),
                "priority": user_input.priority,
                **user_input.context
            }
            
            # Log fact extraction invocation
            logger.info(
                "fact_extraction_invoked",
                stage="fact_extraction",
                context_keys=list(context.keys())
            )
            
            # Log what we're sending to LLM
            logger.info(
                "llm_input_prepared",
                stage="perception",
                layer="perception",
                user_query=user_input.query,
                user_query_length=len(user_input.query),
                context_provided=context,
                will_use_system_prompt=True
            )
            
            # Call specialized perception LLM with timing
            with LogDuration(logger, "llm_perception_call", llm_provider="gemini"):
                llm_response = await call_perception_llm(
                    user_input=user_input.query,
                    context=context
                )
            
            # Log what we received from LLM
            logger.info(
                "llm_output_received",
                stage="perception",
                layer="perception",
                response_length=len(llm_response.text) if hasattr(llm_response, 'text') else 0,
                response_preview=llm_response.text[:500] if hasattr(llm_response, 'text') else None,
                tokens_used=llm_response.tokens_used if hasattr(llm_response, 'tokens_used') else 0
            )
            
            # Parse LLM response
            logger.debug(
                "parsing_llm_response",
                response_length=len(llm_response.text) if hasattr(llm_response, 'text') else 0
            )
            
            perception_output = self._parse_llm_response(llm_response.text, user_input)
            
            # Log extracted facts
            logger.info(
                "facts_extracted",
                stage="fact_extraction",
                primary_intent=perception_output.primary_intent.value,
                secondary_intents=[i.value for i in perception_output.secondary_intents],
                entity_count=len(perception_output.entities),
                entities=[{
                    "name": e.name,
                    "value": str(e.value)[:50]  # Limit length
                } for e in perception_output.entities],
                confidence=perception_output.confidence
            )
            
            # Validate and enhance the output
            perception_output = self._validate_and_enhance(perception_output, user_input)
            
            # Update performance metrics
            self._successful_calls += 1
            
            logger.info(
                "perception_completed",
                stage="perception",
                success=True,
                entities_extracted=len(perception_output.entities),
                primary_intent=perception_output.primary_intent.value,
                confidence=perception_output.confidence
            )
            
            return perception_output
            
        except Exception as e:
            logger.error(
                "perception_failed",
                stage="perception",
                error=str(e),
                error_type=type(e).__name__,
                query_preview=user_input.query[:100],
                exc_info=True
            )
            
            # Convert to PerceptionError for consistent error handling
            if isinstance(e, PerceptionError):
                raise
            else:
                raise PerceptionError(f"Failed to process user input: {str(e)}")
    
    def _parse_llm_response(self, llm_text: str, user_input: UserInput) -> PerceptionOutput:
        """
        Parse LLM response into PerceptionOutput structure.
        
        Args:
            llm_text: Raw text response from LLM
            user_input: Original user input for context
            
        Returns:
            Parsed PerceptionOutput
            
        Raises:
            PerceptionError: If response cannot be parsed
        """
        try:
            # Try to extract JSON from the response
            json_start = llm_text.find('{')
            json_end = llm_text.rfind('}') + 1
            
            if json_start == -1 or json_end == 0:
                raise PerceptionError("No JSON found in LLM response")
            
            json_text = llm_text[json_start:json_end]
            response_data = json.loads(json_text)
            
            # Extract and validate fields
            primary_intent = self._parse_intent(response_data.get('primary_intent', 'unknown'))
            secondary_intents = [
                self._parse_intent(intent) 
                for intent in response_data.get('secondary_intents', [])
            ]
            
            # Parse entities
            entities = []
            for entity_data in response_data.get('entities', []):
                # Get entity value and convert to appropriate type
                entity_value = entity_data.get('value', '')
                
                # Convert boolean to string for Pydantic validation
                if isinstance(entity_value, bool):
                    entity_value = str(entity_value)
                # Convert numbers to strings
                elif isinstance(entity_value, (int, float)) and not isinstance(entity_value, bool):
                    entity_value = str(entity_value)
                
                entity = ExtractedEntity(
                    name=entity_data.get('name', 'unknown'),
                    value=entity_value,
                    confidence=float(entity_data.get('confidence', 0.5)),
                    source_text=entity_data.get('source_text')
                )
                entities.append(entity)
            
            # Parse task types
            task_types = [
                self._parse_task_type(task) 
                for task in response_data.get('task_types', [])
            ]
            
            return PerceptionOutput(
                primary_intent=primary_intent,
                secondary_intents=secondary_intents,
                entities=entities,
                task_types=task_types,
                confidence=float(response_data.get('confidence', 0.5)),
                reasoning=response_data.get('reasoning', ''),
                requires_clarification=response_data.get('requires_clarification', False),
                clarification_questions=response_data.get('clarification_questions', [])
            )
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in LLM response: {e}")
            self.logger.debug(f"Raw LLM response: {llm_text}")
            raise PerceptionError("LLM returned invalid JSON format")
            
        except KeyError as e:
            self.logger.error(f"Missing required field in LLM response: {e}")
            raise PerceptionError(f"LLM response missing required field: {e}")
            
        except Exception as e:
            self.logger.error(f"Error parsing LLM response: {e}")
            raise PerceptionError(f"Failed to parse LLM response: {str(e)}")
    
    def _parse_intent(self, intent_str: str) -> IntentType:
        """Parse intent string to IntentType enum."""
        try:
            # Normalize intent string
            normalized = intent_str.lower().strip()
            
            # Map common variations to standard intents
            intent_mapping = {
                'solve_math': IntentType.SOLVE_MATH,
                'solve_equation': IntentType.SOLVE_MATH,
                'math': IntentType.SOLVE_MATH,
                'calculate': IntentType.SOLVE_MATH,
                'create_presentation': IntentType.CREATE_PRESENTATION,
                'create_ppt': IntentType.CREATE_PRESENTATION,
                'powerpoint': IntentType.CREATE_PRESENTATION,
                'presentation': IntentType.CREATE_PRESENTATION,
                'send_email': IntentType.SEND_EMAIL,
                'email': IntentType.SEND_EMAIL,
                'multi_task': IntentType.MULTI_TASK,
                'multiple': IntentType.MULTI_TASK,
                'question_answer': IntentType.QUESTION_ANSWER,
                'question': IntentType.QUESTION_ANSWER,
                'qa': IntentType.QUESTION_ANSWER,
                'file_operation': IntentType.FILE_OPERATION,
                'file': IntentType.FILE_OPERATION,
                'unknown': IntentType.UNKNOWN
            }
            
            return intent_mapping.get(normalized, IntentType.UNKNOWN)
            
        except Exception:
            return IntentType.UNKNOWN
    
    def _parse_task_type(self, task_str: str) -> TaskType:
        """Parse task type string to TaskType enum."""
        try:
            # Normalize task string
            normalized = task_str.lower().strip()
            
            # Map task strings to TaskType enum
            task_mapping = {
                'solve_equation': TaskType.SOLVE_EQUATION,
                'solve_calculus': TaskType.SOLVE_CALCULUS, 
                'plot_graph': TaskType.PLOT_GRAPH,
                'open_powerpoint': TaskType.OPEN_POWERPOINT,
                'create_slide': TaskType.CREATE_SLIDE,
                'draw_rectangle_with_text': TaskType.DRAW_TEXT,
                'draw_text': TaskType.DRAW_TEXT,
                'save_presentation': TaskType.SAVE_PRESENTATION,
                'send-email': TaskType.SEND_EMAIL_SIMPLE,
                'send_email': TaskType.SEND_EMAIL_SIMPLE,
                'send-email-with-attachment': TaskType.SEND_EMAIL_ATTACHMENT,
                'send_email_attachment': TaskType.SEND_EMAIL_ATTACHMENT,
                'get-emails': TaskType.GET_EMAILS,
                'get_emails': TaskType.GET_EMAILS
            }
            
            return task_mapping.get(normalized, TaskType.SOLVE_EQUATION)  # Default fallback
            
        except Exception:
            return TaskType.SOLVE_EQUATION
    
    def _validate_and_enhance(self, output: PerceptionOutput, user_input: UserInput) -> PerceptionOutput:
        """
        Validate perception output and enhance with additional logic.
        
        Args:
            output: Initial perception output
            user_input: Original user input
            
        Returns:
            Enhanced and validated perception output
        """
        # Confidence validation
        if output.confidence < 0.3:
            output.requires_clarification = True
            output.clarification_questions = output.clarification_questions or [
                "Could you please rephrase your request more clearly?",
                "What specific action would you like me to take?"
            ]
        
        # Entity validation and enhancement
        enhanced_entities = []
        for entity in output.entities:
            # Enhance mathematical entities
            if entity.name in ['equations', 'expressions', 'formula']:
                entity = self._enhance_math_entity(entity, user_input.query)
            
            # Enhance email entities  
            elif entity.name in ['email_addresses', 'emails', 'recipients']:
                entity = self._enhance_email_entity(entity)
            
            enhanced_entities.append(entity)
        
        output.entities = enhanced_entities
        
        # Task type validation
        if not output.task_types and output.primary_intent != IntentType.UNKNOWN:
            # Infer task types from intent
            output.task_types = self._infer_task_types(output.primary_intent, output.entities)
        
        # Multi-task detection enhancement
        if len(output.secondary_intents) > 0 and output.primary_intent != IntentType.MULTI_TASK:
            output.primary_intent = IntentType.MULTI_TASK
            output.secondary_intents.insert(0, output.primary_intent)
        
        return output
    
    def _enhance_math_entity(self, entity: ExtractedEntity, query: str) -> ExtractedEntity:
        """Enhance mathematical expression entities."""
        if isinstance(entity.value, str):
            # Clean up mathematical expressions
            cleaned_value = entity.value.strip()
            
            # Normalize implicit multiplication (e.g., "2x" -> "2*x", "3y" -> "3*y")
            import re
            # Match patterns like: digit+letter, or closing_paren+letter, or letter+opening_paren
            cleaned_value = re.sub(r'(\d)([a-zA-Z])', r'\1*\2', cleaned_value)  # 2x -> 2*x
            cleaned_value = re.sub(r'(\))([a-zA-Z])', r'\1*\2', cleaned_value)  # )x -> )*x
            cleaned_value = re.sub(r'([a-zA-Z])(\()', r'\1*\2', cleaned_value)  # x( -> x*(
            
            # Update the entity value with normalized version
            entity.value = cleaned_value
            
            # Common mathematical patterns
            if '=' in cleaned_value and ('x' in cleaned_value or 'y' in cleaned_value):
                entity.name = 'equations'
                entity.confidence = min(entity.confidence + 0.1, 1.0)
            elif any(op in cleaned_value for op in ['d/dx', 'derivative', 'integrate']):
                entity.name = 'calculus_expressions'
                entity.confidence = min(entity.confidence + 0.1, 1.0)
        
        return entity
    
    def _enhance_email_entity(self, entity: ExtractedEntity) -> ExtractedEntity:
        """Enhance email address entities."""
        import re
        
        if isinstance(entity.value, str):
            # Validate email format
            email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            if re.match(email_pattern, entity.value):
                entity.confidence = min(entity.confidence + 0.2, 1.0)
            else:
                entity.confidence = max(entity.confidence - 0.2, 0.0)
        
        return entity
    
    def _infer_task_types(self, intent: IntentType, entities: List[ExtractedEntity]) -> List[TaskType]:
        """Infer required task types from intent and entities."""
        task_types = []
        
        if intent == IntentType.SOLVE_MATH:
            # Check for specific math operations
            has_equations = any(e.name in ['equations', 'expressions'] for e in entities)
            has_calculus = any(e.name == 'calculus_expressions' for e in entities)
            
            if has_calculus:
                task_types.append(TaskType.SOLVE_CALCULUS)
            elif has_equations:
                task_types.append(TaskType.SOLVE_EQUATION)
            else:
                task_types.append(TaskType.SOLVE_EQUATION)  # Default
        
        elif intent == IntentType.CREATE_PRESENTATION:
            task_types.extend([
                TaskType.OPEN_POWERPOINT,
                TaskType.CREATE_SLIDE,
                TaskType.DRAW_TEXT,
                TaskType.SAVE_PRESENTATION
            ])
        
        elif intent == IntentType.SEND_EMAIL:
            # Check if attachments mentioned
            has_attachments = any('attachment' in str(e.value).lower() for e in entities)
            if has_attachments:
                task_types.append(TaskType.SEND_EMAIL_ATTACHMENT)
            else:
                task_types.append(TaskType.SEND_EMAIL_SIMPLE)
        
        return task_types
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Get perception layer performance metrics.
        
        Returns:
            Dictionary with performance statistics
        """
        if self._total_calls == 0:
            return {
                "total_calls": 0,
                "success_rate": 0.0,
                "average_processing_time_ms": 0.0
            }
        
        return {
            "total_calls": self._total_calls,
            "successful_calls": self._successful_calls,
            "success_rate": (self._successful_calls / self._total_calls) * 100,
            "average_processing_time_ms": (self._total_processing_time / self._total_calls) * 1000
        }
    
    def reset_metrics(self) -> None:
        """Reset performance tracking metrics."""
        self._total_calls = 0
        self._successful_calls = 0
        self._total_processing_time = 0.0
        self.logger.info("Perception layer metrics reset")


# Export main class and exception
__all__ = ['PerceptionLayer', 'PerceptionError']