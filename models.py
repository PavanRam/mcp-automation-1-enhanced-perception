"""
Pydantic data models for the Cognitive Architecture system.

Defines all data structures used between cognitive layers:
- UserInput: Raw user queries and context
- PerceptionOutput: Extracted intents and entities  
- MemoryData: User preferences and conversation history
- ActionPlan: Structured task execution plans
- ActionResult: Tool execution results
- ExecutionReport: Final system outputs

All models include validation, serialization, and comprehensive documentation.
"""

from typing import List, Dict, Any, Optional, Union, Literal
from pydantic import BaseModel, Field, ConfigDict, validator
from datetime import datetime
from enum import Enum


# =============================================================================
# ENUMERATIONS AND TYPE DEFINITIONS
# =============================================================================

class IntentType(str, Enum):
    """Enumeration of supported user intents."""
    SOLVE_MATH = "solve_math"
    CREATE_PRESENTATION = "create_presentation"
    SEND_EMAIL = "send_email"
    MULTI_TASK = "multi_task"
    QUESTION_ANSWER = "question_answer"
    FILE_OPERATION = "file_operation"
    UNKNOWN = "unknown"


class TaskType(str, Enum):
    """Enumeration of specific task types for multi-task workflows."""
    SOLVE_EQUATION = "solve_equation"
    SOLVE_CALCULUS = "solve_calculus"
    PLOT_GRAPH = "plot_graph"
    OPEN_POWERPOINT = "open_powerpoint"
    CREATE_SLIDE = "create_slide"
    DRAW_TEXT = "draw_rectangle_with_text"
    SAVE_PRESENTATION = "save_presentation"
    SEND_EMAIL_SIMPLE = "send-email"
    SEND_EMAIL_ATTACHMENT = "send-email-with-attachment"
    GET_EMAILS = "get-emails"


class LLMProvider(str, Enum):
    """Supported LLM providers."""
    GEMINI = "gemini"
    OLLAMA = "ollama"


class ActionStatus(str, Enum):
    """Status values for action execution."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


# =============================================================================
# INPUT MODELS (User → System)
# =============================================================================

class UserInput(BaseModel):
    """
    Raw user input with context and metadata.
    
    This is the initial input to the perception layer, containing
    the user's query and any relevant context information.
    """
    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra='allow'
    )
    
    query: str = Field(
        ...,
        description="The user's primary query or request",
        min_length=1,
        max_length=10000
    )
    
    session_id: Optional[str] = Field(
        default=None,
        description="Unique session identifier for conversation tracking"
    )
    
    user_id: Optional[str] = Field(
        default="default_user",
        description="User identifier for personalization"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="When the input was received"
    )
    
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional context like previous queries, file paths, etc."
    )
    
    priority: int = Field(
        default=1,
        description="Query priority (1=low, 5=high)",
        ge=1,
        le=5
    )


# =============================================================================
# PERCEPTION LAYER MODELS
# =============================================================================

class ExtractedEntity(BaseModel):
    """A single extracted entity from user input."""
    
    name: str = Field(
        ...,
        description="Entity name/key (e.g., 'equations', 'email_addresses')"
    )
    
    value: Union[str, List[str], Dict[str, Any]] = Field(
        ...,
        description="Entity value(s) extracted from input"
    )
    
    confidence: float = Field(
        default=1.0,
        description="Confidence score for extraction accuracy",
        ge=0.0,
        le=1.0
    )
    
    source_text: Optional[str] = Field(
        default=None,
        description="Original text span that contained this entity"
    )


class PerceptionOutput(BaseModel):
    """
    Structured output from the perception layer.
    
    Contains the AI's understanding of user intent and extracted entities
    that will guide subsequent processing layers.
    """
    model_config = ConfigDict(validate_assignment=True)
    
    primary_intent: IntentType = Field(
        ...,
        description="Main intent detected from user input"
    )
    
    secondary_intents: List[IntentType] = Field(
        default_factory=list,
        description="Additional intents for multi-task queries"
    )
    
    entities: List[ExtractedEntity] = Field(
        default_factory=list,
        description="Structured data extracted from user input"
    )
    
    task_types: List[TaskType] = Field(
        default_factory=list,
        description="Specific task types required for execution"
    )
    
    confidence: float = Field(
        default=1.0,
        description="Overall confidence in perception accuracy",
        ge=0.0,
        le=1.0
    )
    
    reasoning: str = Field(
        default="",
        description="Explanation of how the intent was determined"
    )
    
    requires_clarification: bool = Field(
        default=False,
        description="Whether user input needs clarification"
    )
    
    clarification_questions: List[str] = Field(
        default_factory=list,
        description="Questions to ask user for clarification"
    )
    
    def get_entity_value(self, name: str, default: Any = None) -> Any:
        """Get value of a specific entity by name."""
        for entity in self.entities:
            if entity.name == name:
                return entity.value
        return default
    
    def has_entity(self, name: str) -> bool:
        """Check if a specific entity was extracted."""
        return any(entity.name == name for entity in self.entities)


# =============================================================================
# MEMORY LAYER MODELS
# =============================================================================

class UserPreferences(BaseModel):
    """User's stored preferences for personalization."""
    
    # PowerPoint Preferences
    powerpoint_background_color: str = Field(
        default="#FFFFFF",
        description="Default slide background color"
    )
    
    powerpoint_font_family: str = Field(
        default="Calibri",
        description="Default font family for slides"
    )
    
    powerpoint_font_size: int = Field(
        default=24,
        description="Default font size for slide text"
    )
    
    powerpoint_template: str = Field(
        default="blank",
        description="Preferred PowerPoint template"
    )
    
    # Email Preferences
    email_signature: str = Field(
        default="Best regards,\nCognitive Assistant",
        description="Default email signature"
    )
    
    email_template: str = Field(
        default="professional",
        description="Preferred email template style"
    )
    
    default_email_subject_prefix: str = Field(
        default="[Cognitive Assistant]",
        description="Prefix for generated email subjects"
    )
    
    # Math Preferences
    math_precision: int = Field(
        default=10,
        description="Number of decimal places for math results"
    )
    
    math_show_steps: bool = Field(
        default=True,
        description="Whether to show solution steps"
    )
    
    math_graphing_enabled: bool = Field(
        default=True,
        description="Whether to generate graphs for equations"
    )
    
    # General Preferences
    preferred_output_format: str = Field(
        default="detailed",
        description="Preferred level of detail in responses"
    )
    
    timezone: str = Field(
        default="UTC",
        description="User's timezone for scheduling"
    )
    
    language: str = Field(
        default="en",
        description="Preferred language code"
    )


class ConversationEntry(BaseModel):
    """A single entry in conversation history."""
    
    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="When this interaction occurred"
    )
    
    user_input: str = Field(
        ...,
        description="Original user query"
    )
    
    system_response: str = Field(
        ...,
        description="System's response to the query"
    )
    
    success: bool = Field(
        default=True,
        description="Whether the interaction was successful"
    )
    
    tasks_completed: List[str] = Field(
        default_factory=list,
        description="List of tasks that were completed"
    )


class MemoryData(BaseModel):
    """Complete memory system data structure."""
    
    user_preferences: UserPreferences = Field(
        default_factory=UserPreferences,
        description="User's stored preferences"
    )
    
    conversation_history: List[ConversationEntry] = Field(
        default_factory=list,
        description="Recent conversation history"
    )
    
    last_updated: datetime = Field(
        default_factory=datetime.now,
        description="When memory was last modified"
    )
    
    session_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Context maintained within current session"
    )


# =============================================================================
# DECISION LAYER MODELS
# =============================================================================

class ToolCall(BaseModel):
    """Specification for a single tool execution."""
    
    tool_name: str = Field(
        ...,
        description="Name of the MCP tool to call"
    )
    
    arguments: Dict[str, Any] = Field(
        default_factory=dict,
        description="Arguments to pass to the tool"
    )
    
    expected_output: Optional[str] = Field(
        default=None,
        description="Description of expected tool output"
    )
    
    depends_on: List[int] = Field(
        default_factory=list,
        description="Indices of tasks this depends on (for ordering)"
    )
    
    timeout_seconds: int = Field(
        default=60,
        description="Maximum execution time for this tool"
    )
    
    retry_count: int = Field(
        default=3,
        description="Number of retry attempts on failure"
    )
    
    critical: bool = Field(
        default=False,
        description="Whether failure should abort entire plan"
    )


class ActionPlan(BaseModel):
    """
    Complete execution plan generated by decision layer.
    
    Contains ordered list of tool calls with dependencies,
    user preferences to apply, and execution strategy.
    """
    model_config = ConfigDict(validate_assignment=True)
    
    tasks: List[ToolCall] = Field(
        ...,
        description="Ordered list of tool calls to execute",
        min_length=1
    )
    
    execution_strategy: Literal["sequential", "parallel", "mixed"] = Field(
        default="sequential",
        description="How to execute the tasks"
    )
    
    user_preferences: UserPreferences = Field(
        ...,
        description="User preferences to apply during execution"
    )
    
    estimated_duration_seconds: int = Field(
        default=60,
        description="Estimated total execution time"
    )
    
    requires_user_confirmation: bool = Field(
        default=False,
        description="Whether to ask user before execution"
    )
    
    plan_reasoning: str = Field(
        default="",
        description="Explanation of why this plan was chosen"
    )
    
    alternative_plans: List[str] = Field(
        default_factory=list,
        description="Brief descriptions of alternative approaches"
    )
    
    @validator('tasks')
    def validate_dependencies(cls, tasks):
        """Validate that task dependencies are valid."""
        max_index = len(tasks) - 1
        for i, task in enumerate(tasks):
            for dep in task.depends_on:
                if dep >= i:
                    raise ValueError(f"Task {i} cannot depend on task {dep} (must be earlier)")
                if dep < 0 or dep > max_index:
                    raise ValueError(f"Invalid dependency index {dep} for task {i}")
        return tasks


# =============================================================================
# ACTION LAYER MODELS
# =============================================================================

class ActionResult(BaseModel):
    """Result of executing a single tool call."""
    
    tool_name: str = Field(
        ...,
        description="Name of the tool that was executed"
    )
    
    arguments: Dict[str, Any] = Field(
        ...,
        description="Arguments that were passed to the tool"
    )
    
    status: ActionStatus = Field(
        ...,
        description="Execution status"
    )
    
    output: Optional[Any] = Field(
        default=None,
        description="Raw output returned by the tool"
    )
    
    processed_output: Optional[str] = Field(
        default=None,
        description="Human-readable processed output"
    )
    
    error_message: Optional[str] = Field(
        default=None,
        description="Error message if execution failed"
    )
    
    execution_time_ms: float = Field(
        default=0.0,
        description="Time taken to execute this tool"
    )
    
    retry_attempts: int = Field(
        default=0,
        description="Number of retry attempts made"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="When this tool was executed"
    )
    
    verification_passed: bool = Field(
        default=True,
        description="Whether LLM verification confirmed success"
    )
    
    @property
    def success(self) -> bool:
        """Whether this action completed successfully."""
        return self.status == ActionStatus.SUCCESS
    
    @property
    def failed(self) -> bool:
        """Whether this action failed."""
        return self.status == ActionStatus.FAILED


class ExecutionReport(BaseModel):
    """
    Final report of complete query execution.
    
    Summarizes the entire cognitive pipeline execution,
    including successes, failures, and final user message.
    """
    model_config = ConfigDict(validate_assignment=True)
    
    original_query: str = Field(
        ...,
        description="Original user input query"
    )
    
    plan: Optional[ActionPlan] = Field(
        default=None,
        description="The action plan that was executed"
    )
    
    results: List[ActionResult] = Field(
        default_factory=list,
        description="Results from each tool execution"
    )
    
    overall_success: bool = Field(
        ...,
        description="Whether the entire query was successful"
    )
    
    final_message: str = Field(
        ...,
        description="Human-readable summary for the user"
    )
    
    total_execution_time_ms: float = Field(
        default=0.0,
        description="Total time for complete execution"
    )
    
    tasks_completed: int = Field(
        default=0,
        description="Number of tasks successfully completed"
    )
    
    tasks_failed: int = Field(
        default=0,
        description="Number of tasks that failed"
    )
    
    generated_files: List[str] = Field(
        default_factory=list,
        description="Paths to files created during execution"
    )
    
    emails_sent: List[str] = Field(
        default_factory=list,
        description="Email addresses that received messages"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="When execution completed"
    )
    
    def add_result(self, result: ActionResult) -> None:
        """Add an action result and update counters."""
        self.results.append(result)
        if result.success:
            self.tasks_completed += 1
        else:
            self.tasks_failed += 1
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        total_tasks = len(self.results)
        if total_tasks == 0:
            return 0.0
        return (self.tasks_completed / total_tasks) * 100


# =============================================================================
# LLM INTEGRATION MODELS
# =============================================================================

class LLMResponse(BaseModel):
    """Structured response from LLM API calls."""
    
    text: str = Field(
        ...,
        description="Generated text response"
    )
    
    tokens_used: int = Field(
        default=0,
        description="Number of tokens consumed"
    )
    
    model: str = Field(
        ...,
        description="Model that generated the response"
    )
    
    provider: LLMProvider = Field(
        ...,
        description="Which LLM provider was used"
    )
    
    temperature: float = Field(
        default=0.0,
        description="Temperature setting used"
    )
    
    response_time_ms: float = Field(
        default=0.0,
        description="Time taken to generate response"
    )
    
    raw_response: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Full raw API response for debugging"
    )


class LLMConfig(BaseModel):
    """Configuration for LLM API calls."""
    
    provider: LLMProvider = Field(
        ...,
        description="Which LLM provider to use"
    )
    
    model: str = Field(
        ...,
        description="Specific model name"
    )
    
    temperature: float = Field(
        default=0.0,
        description="Sampling temperature",
        ge=0.0,
        le=2.0
    )
    
    max_tokens: int = Field(
        default=2048,
        description="Maximum tokens to generate",
        gt=0
    )
    
    timeout_seconds: int = Field(
        default=120,
        description="Request timeout"
    )
    
    system_prompt: Optional[str] = Field(
        default=None,
        description="System prompt to use"
    )


# =============================================================================
# ERROR HANDLING MODELS
# =============================================================================

class CognitiveError(BaseModel):
    """Structured error information."""
    
    layer: str = Field(
        ...,
        description="Which cognitive layer generated the error"
    )
    
    error_type: str = Field(
        ...,
        description="Type of error (validation, execution, etc.)"
    )
    
    message: str = Field(
        ...,
        description="Human-readable error message"
    )
    
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional error context"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.now,
        description="When the error occurred"
    )
    
    recoverable: bool = Field(
        default=True,
        description="Whether the error can be recovered from"
    )


# =============================================================================
# UTILITY MODELS
# =============================================================================

class SystemStatus(BaseModel):
    """Overall system health and status."""
    
    llm_provider: LLMProvider = Field(
        ...,
        description="Currently active LLM provider"
    )
    
    mcp_servers_available: List[str] = Field(
        default_factory=list,
        description="List of available MCP servers"
    )
    
    memory_backend: str = Field(
        default="json",
        description="Active memory backend"
    )
    
    logging_enabled: bool = Field(
        default=True,
        description="Whether logging is active"
    )
    
    last_health_check: datetime = Field(
        default_factory=datetime.now,
        description="Last system health check"
    )


# =============================================================================
# EXPORT ALL MODELS
# =============================================================================

__all__ = [
    # Enums
    "IntentType",
    "TaskType", 
    "LLMProvider",
    "ActionStatus",
    
    # Input Models
    "UserInput",
    
    # Perception Models
    "ExtractedEntity",
    "PerceptionOutput",
    
    # Memory Models
    "UserPreferences",
    "ConversationEntry", 
    "MemoryData",
    
    # Decision Models
    "ToolCall",
    "ActionPlan",
    
    # Action Models
    "ActionResult",
    "ExecutionReport",
    
    # LLM Models
    "LLMResponse",
    "LLMConfig",
    
    # Error Models
    "CognitiveError",
    
    # Utility Models
    "SystemStatus"
]