"""
Cognitive Layers for AI Agent Architecture.

This package implements the four-layer cognitive architecture:
- Perception: Intent extraction and entity recognition from user input
- Memory: User preferences and conversation history management  
- Decision: Action plan generation based on perception and memory
- Action: MCP tool execution and result verification

Each layer operates independently and communicates through well-defined
Pydantic models, enabling modular testing and development.
"""

from .perception import PerceptionLayer, PerceptionError
from .memory import MemoryLayer, MemoryError  
from .decision import DecisionLayer, DecisionError
from .action import ActionLayer, ActionError

# Version information
__version__ = "1.0.0"
__author__ = "Cognitive Architecture Team"

# Layer instances (initialized on first import)
_perception_layer = None
_memory_layer = None  
_decision_layer = None
_action_layer = None


def get_perception_layer() -> PerceptionLayer:
    """
    Get the global perception layer instance.
    
    Returns:
        PerceptionLayer instance
    """
    global _perception_layer
    if _perception_layer is None:
        _perception_layer = PerceptionLayer()
    return _perception_layer


def get_memory_layer() -> MemoryLayer:
    """
    Get the global memory layer instance.
    
    Returns:
        MemoryLayer instance
    """
    global _memory_layer
    if _memory_layer is None:
        _memory_layer = MemoryLayer()
    return _memory_layer


def get_decision_layer() -> DecisionLayer:
    """
    Get the global decision layer instance.
    
    Returns:
        DecisionLayer instance
    """
    global _decision_layer
    if _decision_layer is None:
        _decision_layer = DecisionLayer()
    return _decision_layer


def get_action_layer() -> ActionLayer:
    """
    Get the global action layer instance.
    
    Returns:
        ActionLayer instance
    """
    global _action_layer
    if _action_layer is None:
        _action_layer = ActionLayer()
    return _action_layer


def reset_all_layers() -> None:
    """
    Reset all layer instances (useful for testing).
    
    This will force recreation of all layer instances on next access.
    """
    global _perception_layer, _memory_layer, _decision_layer, _action_layer
    _perception_layer = None
    _memory_layer = None
    _decision_layer = None
    _action_layer = None


# Export all classes and functions
__all__ = [
    # Layer classes
    'PerceptionLayer',
    'MemoryLayer', 
    'DecisionLayer',
    'ActionLayer',
    
    # Exception classes
    'PerceptionError',
    'MemoryError',
    'DecisionError', 
    'ActionExecutionError',
    
    # Utility functions
    'get_perception_layer',
    'get_memory_layer',
    'get_decision_layer', 
    'get_action_layer',
    'reset_all_layers'
]