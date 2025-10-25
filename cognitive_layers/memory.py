"""
Memory Layer for Cognitive Architecture.

The memory layer manages:
- User preferences (PowerPoint styles, email templates, math settings)
- Conversation history (previous queries and responses)
- Session context (temporary data for current session)
- Persistent storage using JSON files with atomic writes

Provides fast access to personalization data and maintains conversation
continuity across multiple interactions.
"""

import json
import os
import time
import tempfile
import shutil
from typing import Dict, Any, List, Optional, Union
from datetime import datetime, timedelta
from pathlib import Path

from models import (
    MemoryData,
    UserPreferences, 
    ConversationEntry,
    UserInput,
    PerceptionOutput
)
from logger import get_logger, log_layer_start, log_layer_end, log_error


class MemoryError(Exception):
    """Raised when memory layer operations fail."""
    pass


class MemoryLayer:
    """
    Cognitive layer responsible for managing user preferences and conversation history.
    
    The memory layer provides personalization capabilities and maintains context
    across multiple interactions, enabling the system to adapt to user preferences
    and reference previous conversations.
    """
    
    def __init__(self, memory_dir: str = "memory"):
        """
        Initialize the memory layer.
        
        Args:
            memory_dir: Directory path for storing memory files
        """
        self.logger = get_logger('cognitive.memory')
        self.memory_dir = Path(memory_dir)
        
        # Ensure memory directory exists
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        
        # File paths for different memory types
        self.preferences_file = self.memory_dir / "user_prefs.json"
        self.history_file = self.memory_dir / "conversation_history.json"
        self.session_file = self.memory_dir / "session_context.json"
        
        # In-memory caches for performance
        self._preferences_cache: Optional[UserPreferences] = None
        self._history_cache: Optional[List[ConversationEntry]] = None
        self._session_cache: Dict[str, Any] = {}
        
        # Cache timestamps for invalidation
        self._preferences_cache_time: float = 0
        self._history_cache_time: float = 0
        
        # Performance tracking
        self._cache_hits = 0
        self._cache_misses = 0
        self._file_reads = 0
        self._file_writes = 0
        
        self.logger.info(f"Memory layer initialized | Directory: {self.memory_dir}")
        
        # Initialize default preferences if file doesn't exist
        self._ensure_default_preferences()
    
    async def get_preferences(self, user_id: str = "default_user") -> UserPreferences:
        """
        Retrieve user preferences with caching.
        
        Args:
            user_id: User identifier (for future multi-user support)
            
        Returns:
            UserPreferences object with user's stored preferences
            
        Raises:
            MemoryError: If preferences cannot be loaded
        """
        log_layer_start('memory', 'get_preferences', user_id=user_id)
        
        try:
            # Check cache validity (5 minute TTL)
            current_time = time.time()
            cache_ttl = 300  # 5 minutes
            
            if (self._preferences_cache is not None and 
                (current_time - self._preferences_cache_time) < cache_ttl):
                self._cache_hits += 1
                log_layer_end('memory', 'get_preferences', success=True, cached=True)
                return self._preferences_cache
            
            # Cache miss - load from file
            self._cache_misses += 1
            preferences = self._load_preferences_from_file()
            
            # Update cache
            self._preferences_cache = preferences
            self._preferences_cache_time = current_time
            
            log_layer_end('memory', 'get_preferences', success=True, cached=False)
            return preferences
            
        except Exception as e:
            log_error('memory', e, 'get_preferences', user_id=user_id)
            raise MemoryError(f"Failed to load user preferences: {str(e)}")
    
    async def update_preferences(
        self, 
        preferences: UserPreferences, 
        user_id: str = "default_user"
    ) -> None:
        """
        Update user preferences with atomic write.
        
        Args:
            preferences: New preferences to save
            user_id: User identifier (for future multi-user support)
            
        Raises:
            MemoryError: If preferences cannot be saved
        """
        log_layer_start('memory', 'update_preferences', user_id=user_id)
        
        try:
            # Validate preferences
            if not isinstance(preferences, UserPreferences):
                raise MemoryError("Invalid preferences type")
            
            # Save to file with atomic write
            self._save_preferences_to_file(preferences)
            
            # Update cache
            self._preferences_cache = preferences
            self._preferences_cache_time = time.time()
            
            log_layer_end('memory', 'update_preferences', success=True)
            
        except Exception as e:
            log_error('memory', e, 'update_preferences', user_id=user_id)
            raise MemoryError(f"Failed to update user preferences: {str(e)}")
    
    async def get_conversation_history(
        self, 
        limit: int = 10, 
        user_id: str = "default_user"
    ) -> List[ConversationEntry]:
        """
        Retrieve recent conversation history.
        
        Args:
            limit: Maximum number of entries to return
            user_id: User identifier (for future multi-user support)
            
        Returns:
            List of recent conversation entries
            
        Raises:
            MemoryError: If history cannot be loaded
        """
        log_layer_start('memory', 'get_conversation_history', limit=limit, user_id=user_id)
        
        try:
            # Check cache validity (1 minute TTL for history)
            current_time = time.time()
            cache_ttl = 60  # 1 minute
            
            if (self._history_cache is not None and 
                (current_time - self._history_cache_time) < cache_ttl):
                self._cache_hits += 1
                recent_history = self._history_cache[-limit:] if limit > 0 else self._history_cache
                log_layer_end('memory', 'get_conversation_history', 
                             success=True, cached=True, entries_returned=len(recent_history))
                return recent_history
            
            # Cache miss - load from file
            self._cache_misses += 1
            history = self._load_history_from_file()
            
            # Update cache
            self._history_cache = history
            self._history_cache_time = current_time
            
            # Return limited results
            recent_history = history[-limit:] if limit > 0 else history
            
            log_layer_end('memory', 'get_conversation_history', 
                         success=True, cached=False, entries_returned=len(recent_history))
            return recent_history
            
        except Exception as e:
            log_error('memory', e, 'get_conversation_history', limit=limit, user_id=user_id)
            raise MemoryError(f"Failed to load conversation history: {str(e)}")
    
    async def add_conversation_entry(
        self, 
        user_input: str,
        system_response: str,
        success: bool = True,
        tasks_completed: Optional[List[str]] = None,
        user_id: str = "default_user"
    ) -> None:
        """
        Add new entry to conversation history.
        
        Args:
            user_input: Original user query
            system_response: System's response
            success: Whether interaction was successful
            tasks_completed: List of tasks that were completed
            user_id: User identifier
            
        Raises:
            MemoryError: If entry cannot be saved
        """
        log_layer_start('memory', 'add_conversation_entry', user_id=user_id)
        
        try:
            # Create new conversation entry
            entry = ConversationEntry(
                timestamp=datetime.now(),
                user_input=user_input,
                system_response=system_response,
                success=success,
                tasks_completed=tasks_completed or []
            )
            
            # Load existing history
            history = await self.get_conversation_history(limit=-1, user_id=user_id)
            
            # Add new entry
            history.append(entry)
            
            # Maintain history size limit (default 100 entries)
            max_history = int(os.getenv("MAX_CONVERSATION_HISTORY", "100"))
            if len(history) > max_history:
                history = history[-max_history:]
            
            # Save to file
            self._save_history_to_file(history)
            
            # Update cache
            self._history_cache = history
            self._history_cache_time = time.time()
            
            log_layer_end('memory', 'add_conversation_entry', success=True, 
                         total_entries=len(history))
            
        except Exception as e:
            log_error('memory', e, 'add_conversation_entry', user_id=user_id)
            raise MemoryError(f"Failed to add conversation entry: {str(e)}")
    
    async def get_session_context(self, key: Optional[str] = None) -> Union[Dict[str, Any], Any]:
        """
        Retrieve session context data.
        
        Args:
            key: Specific context key to retrieve (returns all if None)
            
        Returns:
            Session context data
        """
        if key is None:
            return self._session_cache.copy()
        else:
            return self._session_cache.get(key)
    
    async def set_session_context(self, key: str, value: Any) -> None:
        """
        Set session context data.
        
        Args:
            key: Context key
            value: Context value
        """
        self._session_cache[key] = value
        self.logger.debug(f"Set session context: {key}")
    
    async def clear_session_context(self) -> None:
        """Clear all session context data."""
        self._session_cache.clear()
        self.logger.info("Session context cleared")
    
    def _ensure_default_preferences(self) -> None:
        """Ensure default preferences file exists."""
        if not self.preferences_file.exists():
            default_preferences = UserPreferences()
            try:
                self._save_preferences_to_file(default_preferences)
                self.logger.info("Created default user preferences file")
            except Exception as e:
                self.logger.error(f"Failed to create default preferences: {e}")
    
    def _load_preferences_from_file(self) -> UserPreferences:
        """Load preferences from JSON file."""
        try:
            self._file_reads += 1
            
            if not self.preferences_file.exists():
                self.logger.warning("Preferences file not found, using defaults")
                return UserPreferences()
            
            with open(self.preferences_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            return UserPreferences(**data)
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in preferences file: {e}")
            return UserPreferences()  # Return defaults
            
        except Exception as e:
            self.logger.error(f"Error loading preferences: {e}")
            return UserPreferences()  # Return defaults
    
    def _save_preferences_to_file(self, preferences: UserPreferences) -> None:
        """Save preferences to JSON file with atomic write."""
        try:
            self._file_writes += 1
            
            # Serialize preferences to JSON
            data = preferences.model_dump()
            
            # Atomic write using temporary file
            with tempfile.NamedTemporaryFile(
                mode='w', 
                encoding='utf-8', 
                dir=self.memory_dir,
                delete=False
            ) as temp_file:
                json.dump(data, temp_file, indent=2, ensure_ascii=False)
                temp_file_path = temp_file.name
            
            # Atomic rename
            shutil.move(temp_file_path, self.preferences_file)
            
        except Exception as e:
            # Clean up temp file on error
            if 'temp_file_path' in locals():
                try:
                    os.unlink(temp_file_path)
                except:
                    pass
            raise e
    
    def _load_history_from_file(self) -> List[ConversationEntry]:
        """Load conversation history from JSON file."""
        try:
            self._file_reads += 1
            
            if not self.history_file.exists():
                return []
            
            with open(self.history_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Convert to ConversationEntry objects
            history = []
            for entry_data in data:
                # Handle datetime parsing
                if isinstance(entry_data.get('timestamp'), str):
                    entry_data['timestamp'] = datetime.fromisoformat(entry_data['timestamp'])
                
                entry = ConversationEntry(**entry_data)
                history.append(entry)
            
            return history
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in history file: {e}")
            return []
            
        except Exception as e:
            self.logger.error(f"Error loading conversation history: {e}")
            return []
    
    def _save_history_to_file(self, history: List[ConversationEntry]) -> None:
        """Save conversation history to JSON file with atomic write."""
        try:
            self._file_writes += 1
            
            # Serialize history to JSON
            data = []
            for entry in history:
                entry_data = entry.model_dump()
                # Convert datetime to ISO string
                if isinstance(entry_data.get('timestamp'), datetime):
                    entry_data['timestamp'] = entry_data['timestamp'].isoformat()
                data.append(entry_data)
            
            # Atomic write using temporary file
            with tempfile.NamedTemporaryFile(
                mode='w', 
                encoding='utf-8', 
                dir=self.memory_dir,
                delete=False
            ) as temp_file:
                json.dump(data, temp_file, indent=2, ensure_ascii=False)
                temp_file_path = temp_file.name
            
            # Atomic rename
            shutil.move(temp_file_path, self.history_file)
            
        except Exception as e:
            # Clean up temp file on error
            if 'temp_file_path' in locals():
                try:
                    os.unlink(temp_file_path)
                except:
                    pass
            raise e
    
    async def cleanup_old_entries(self, days_to_keep: int = 30) -> int:
        """
        Clean up old conversation history entries.
        
        Args:
            days_to_keep: Number of days of history to retain
            
        Returns:
            Number of entries removed
        """
        log_layer_start('memory', 'cleanup_old_entries', days_to_keep=days_to_keep)
        
        try:
            history = await self.get_conversation_history(limit=-1)
            
            # Calculate cutoff date
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            
            # Filter out old entries
            original_count = len(history)
            filtered_history = [
                entry for entry in history 
                if entry.timestamp > cutoff_date
            ]
            
            removed_count = original_count - len(filtered_history)
            
            if removed_count > 0:
                # Save filtered history
                self._save_history_to_file(filtered_history)
                
                # Update cache
                self._history_cache = filtered_history
                self._history_cache_time = time.time()
                
                self.logger.info(f"Cleaned up {removed_count} old conversation entries")
            
            log_layer_end('memory', 'cleanup_old_entries', success=True, 
                         entries_removed=removed_count)
            
            return removed_count
            
        except Exception as e:
            log_error('memory', e, 'cleanup_old_entries', days_to_keep=days_to_keep)
            raise MemoryError(f"Failed to cleanup old entries: {str(e)}")
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """
        Get memory layer performance metrics.
        
        Returns:
            Dictionary with performance statistics
        """
        total_requests = self._cache_hits + self._cache_misses
        cache_hit_rate = (self._cache_hits / total_requests * 100) if total_requests > 0 else 0
        
        return {
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
            "cache_hit_rate": cache_hit_rate,
            "file_reads": self._file_reads,
            "file_writes": self._file_writes,
            "preferences_cached": self._preferences_cache is not None,
            "history_cached": self._history_cache is not None,
            "session_context_keys": len(self._session_cache)
        }
    
    def reset_metrics(self) -> None:
        """Reset performance tracking metrics."""
        self._cache_hits = 0
        self._cache_misses = 0
        self._file_reads = 0
        self._file_writes = 0
        self.logger.info("Memory layer metrics reset")


# Export main class and exception
__all__ = ['MemoryLayer', 'MemoryError']