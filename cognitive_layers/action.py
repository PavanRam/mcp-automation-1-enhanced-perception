"""
Action Layer - MCP Tool Execution and Result Management
"""

import asyncio
import os
import time
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# Add project root to path for imports
import sys
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from models import ActionStatus, LLMProvider
from logger import get_logger

# MCP imports
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = get_logger('cognitive.action')

@dataclass
class ActionResult:
    """Result of executing a single action"""
    action_id: str
    status: ActionStatus
    result_data: Any = None
    error_message: Optional[str] = None
    execution_time: float = 0.0
    tool_outputs: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class ExecutionReport:
    """Complete execution report for an action plan"""
    total_actions: int
    successful_actions: int
    failed_actions: int
    execution_time: float
    results: List[ActionResult] = field(default_factory=list)
    final_output: Optional[str] = None
    session_artifacts: Dict[str, Any] = field(default_factory=dict)

class ActionError(Exception):
    """Action layer specific errors"""
    pass

class MCPToolManager:
    """Manages MCP tool sessions and execution"""
    
    def __init__(self):
        self.sessions = {}
        self.tools = {}
        self.tool_to_session = {}
        self.initialized = False
        self._active_contexts = []  # Keep strong references to prevent GC
        
    async def initialize(self):
        """Initialize all MCP server connections"""
        logger.info("Initializing MCP tool manager")
        
        # Note: MCP stdio_client uses anyio task groups that must remain in the same task.
        # We keep references to context managers to prevent premature garbage collection.
        
        try:
            # Server parameters  
            server_configs = {
                'powerpoint': StdioServerParameters(
                    command="uv",
                    args=["run", "mcp-server.py"],
                    env=None
                ),
                'math': StdioServerParameters(
                    command="uv", 
                    args=["run", "math_agent_server.py"],
                    env=None
                ),
                'gmail': StdioServerParameters(
                    command="uv",
                    args=[
                        "run", "gmail-server.py",
                        "--creds-file-path", os.path.abspath(os.getenv("GMAIL_CREDS_PATH", "credentials.json")),
                        "--token-path", os.path.abspath(os.getenv("GMAIL_TOKEN_PATH", "token.json"))
                    ],
                    env=None
                )
            }
            
            logger.info("Starting MCP servers...")
            
            # Initialize each server and keep context references
            for server_name, params in server_configs.items():
                try:
                    logger.info(f"Starting {server_name} server...")
                    
                    # Create context and enter it - keep reference to prevent GC
                    context_gen = stdio_client(params)
                    self._active_contexts.append(context_gen)  # Prevent GC
                    
                    read_stream, write_stream = await context_gen.__aenter__()
                    
                    session = ClientSession(read_stream, write_stream)
                    await session.__aenter__()
                    await session.initialize()
                    
                    # Store session for use
                    self.sessions[server_name] = session
                    
                    logger.info(f"{server_name} server initialized")
                    
                except Exception as e:
                    logger.warning(f"{server_name} server initialization failed: {str(e)}")
                    import traceback
                    logger.debug(traceback.format_exc())
            
            if not self.sessions:
                raise ActionError("No MCP servers could be initialized")
            
            # Get available tools
            await self._discover_tools()
            
            self.initialized = True
            logger.info(f"MCP tool manager initialized successfully with {len(self.sessions)} servers")
                    
        except ActionError:
            raise
        except Exception as e:
            logger.error(f"Failed to initialize MCP tool manager: {str(e)}")
            import traceback
            logger.error(traceback.format_exc())
            raise ActionError(f"MCP initialization failed: {str(e)}")
    
    async def cleanup(self):
        """Cleanup server connections
        
        Note: Due to anyio task group restrictions, we cannot properly
        exit stdio_client contexts that were entered in a different task.
        The sessions will be cleaned up automatically when the program exits.
        This is a known limitation of the MCP stdio transport.
        """
        logger.info("Cleaning up MCP tool manager")
        logger.info("Note: MCP stdio sessions will auto-cleanup on program exit")
        
        # Just clear our references - let Python GC handle the rest
        self.sessions.clear()
        self.tools.clear()
        self.tool_to_session.clear()
        self.initialized = False
        
        logger.info("MCP tool manager cleanup complete")
    
    async def _discover_tools(self):
        """Discover available tools from all sessions"""
        logger.info("Discovering available MCP tools")
        
        for server_name, session in self.sessions.items():
            try:
                tools_result = await session.list_tools()
                for tool in tools_result.tools:
                    self.tools[tool.name] = tool
                    self.tool_to_session[tool.name] = session
                    logger.info(f"Registered tool: {tool.name} from {server_name}")
            except Exception as e:
                logger.warning(f"Failed to get tools from {server_name}: {str(e)}")
    
    async def execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> ActionResult:
        """Execute a specific MCP tool"""
        start_time = time.time()
        action_id = f"{tool_name}_{int(start_time * 1000)}"
        
        logger.info(f"Executing tool: {tool_name} with parameters: {parameters}")
        
        try:
            # Get tool and session
            tool = self.tools.get(tool_name)
            session = self.tool_to_session.get(tool_name)
            
            if not tool or not session:
                raise ActionError(f"Tool '{tool_name}' not found or no session available")
            
            # Validate and convert parameters
            validated_params = self._validate_parameters(tool, parameters)
            
            # Execute tool
            result = await session.call_tool(tool_name, arguments=validated_params)
            
            # Process results
            outputs = []
            if hasattr(result, "content"):
                outputs = [c.text for c in result.content if hasattr(c, "text")]
            
            execution_time = time.time() - start_time
            
            logger.info(f"Tool execution successful: {tool_name} ({execution_time:.2f}s)")
            
            return ActionResult(
                action_id=action_id,
                status=ActionStatus.SUCCESS,
                result_data=result,
                tool_outputs=outputs,
                execution_time=execution_time,
                metadata={"tool_name": tool_name, "parameters": validated_params}
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Tool execution failed: {tool_name} - {str(e)}")
            
            return ActionResult(
                action_id=action_id,
                status=ActionStatus.FAILED,
                error_message=str(e),
                execution_time=execution_time,
                metadata={"tool_name": tool_name, "parameters": parameters}
            )
    
    def _validate_parameters(self, tool, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and convert parameters according to tool schema"""
        validated = {}
        schema_properties = tool.inputSchema.get("properties", {})
        
        for param_name, param_value in parameters.items():
            if param_name not in schema_properties:
                continue
                
            param_info = schema_properties[param_name]
            param_type = param_info.get("type", "string")
            
            try:
                if param_type == "integer":
                    validated[param_name] = int(param_value)
                elif param_type == "number":
                    validated[param_name] = float(param_value)
                elif param_type == "boolean":
                    if isinstance(param_value, str):
                        validated[param_name] = param_value.lower() in ('true', '1', 'yes')
                    else:
                        validated[param_name] = bool(param_value)
                else:
                    validated[param_name] = str(param_value)
            except (ValueError, TypeError) as e:
                logger.warning(f"Parameter conversion failed for {param_name}: {str(e)}")
                validated[param_name] = str(param_value)  # Fallback to string
        
        return validated

class ActionLayer:
    """
    Executes action plans by coordinating MCP tool calls.
    Manages tool execution, dependency resolution, and result aggregation.
    """
    
    def __init__(self):
        logger.info("Action layer initialized")
        self.tool_manager = MCPToolManager()
        self.execution_history = []
        self.session_artifacts = {}
        
    async def execute(self, action_plan, session_context: Optional[Dict[str, Any]] = None) -> ExecutionReport:
        """
        Execute a complete action plan.
        
        Args:
            action_plan: ActionPlan from decision layer
            session_context: Current session state and artifacts
            
        Returns:
            ExecutionReport with execution results and artifacts
        """
        logger.info("Starting action plan execution")
        logger.info(f"Executing plan with {len(action_plan.actions)} actions")
        
        start_time = time.time()
        
        # Initialize MCP tool manager if needed
        if not self.tool_manager.initialized:
            await self.tool_manager.initialize()
        
        # Initialize execution report
        report = ExecutionReport(
            total_actions=len(action_plan.actions),
            successful_actions=0,
            failed_actions=0,
            execution_time=0.0
        )
        
        # Update session artifacts from context
        if session_context:
            self.session_artifacts.update(session_context)
        
        try:
            # Execute actions in order
            for i, action in enumerate(action_plan.actions):
                logger.info(f"Executing action {i+1}/{len(action_plan.actions)}: {action.action_type}")
                
                # Check dependencies
                if not self._check_dependencies(action, report.results):
                    result = ActionResult(
                        action_id=f"action_{i}",
                        status=ActionStatus.SKIPPED,
                        error_message="Dependencies not satisfied"
                    )
                    report.results.append(result)
                    continue
                
                # Map action to tool execution
                tool_result = await self._execute_action(action, i)
                report.results.append(tool_result)
                
                # Update counters
                if tool_result.status == ActionStatus.SUCCESS:
                    report.successful_actions += 1
                    # Store artifacts from successful actions
                    self._extract_artifacts(action, tool_result)
                else:
                    report.failed_actions += 1
                    # Stop on critical failures
                    if action.priority == 1:
                        logger.error(f"Critical action failed: {action.action_type}")
                        break
            
            # Generate final output
            report.final_output = self._generate_final_output(action_plan, report)
            report.session_artifacts = self.session_artifacts.copy()
            
        except Exception as e:
            logger.error(f"Action plan execution failed: {str(e)}")
            report.final_output = f"Execution failed: {str(e)}"
        
        finally:
            report.execution_time = time.time() - start_time
            logger.info(f"Action plan execution completed in {report.execution_time:.2f}s")
            self.execution_history.append(report)
        
        return report
    
    async def _execute_action(self, action, index: int) -> ActionResult:
        """Execute a single action by mapping to appropriate tool"""
        
        # Map action types to tool names
        tool_mapping = {
            "solve_equation": "solve_equation",
            "open_powerpoint": "open_powerpoint",
            "add_slide_content": "draw_rectangle_with_text",  # Use this to add content
            "save_presentation": "save_presentation",
            "close_powerpoint": "close_powerpoint",
            "create_presentation": "open_powerpoint",  # Legacy mapping
            "send_email": "send-email",
            "get_previous_result": "get_session_artifact",  # Custom handler
            "clarify_intent": "clarify_with_user"  # Custom handler
        }
        
        tool_name = tool_mapping.get(action.action_type)
        
        if not tool_name:
            return ActionResult(
                action_id=f"action_{index}",
                status=ActionStatus.FAILED,
                error_message=f"Unknown action type: {action.action_type}"
            )
        
        # Handle special cases
        if action.action_type == "get_previous_result":
            result = self._get_previous_result(action, index)
            result.metadata["action_type"] = action.action_type
            return result
        elif action.action_type == "clarify_intent":
            result = self._clarify_intent(action, index)
            result.metadata["action_type"] = action.action_type
            return result
        elif action.action_type == "add_slide_content":
            # Convert slide content parameters to rectangle with text
            result = await self._add_slide_content(action, index)
            result.metadata["action_type"] = action.action_type
            return result
        elif action.action_type == "close_powerpoint":
            # Execute close and add small delay to ensure file operations complete
            result = await self.tool_manager.execute_tool(tool_name, action.parameters)
            result.metadata["action_type"] = action.action_type
            # Small delay to ensure file system flushes
            import asyncio
            await asyncio.sleep(0.3)
            logger.info("PowerPoint closed, file operations should be complete")
            return result
        elif action.action_type == "send_email":
            # Check if Decision layer instructed us to use presentation attachment
            logger.info(f"Processing send_email action. Parameters: {list(action.parameters.keys())}")
            logger.info(f"use_presentation_attachment flag: {action.parameters.get('use_presentation_attachment')}")
            
            if action.parameters.get("use_presentation_attachment"):
                presentation_path = self.session_artifacts.get("save_presentation_result")
                logger.info(f"Session artifacts keys: {list(self.session_artifacts.keys())}")
                logger.info(f"Presentation path from artifacts: {presentation_path}")
                
                if presentation_path:
                    logger.info(f"Attaching presentation as instructed by Decision layer: {presentation_path}")
                    # Verify file exists before attaching
                    import os
                    if os.path.exists(presentation_path):
                        logger.info(f"✅ File verified to exist: {presentation_path}")
                        action.parameters["attachment_path"] = presentation_path
                        logger.info(f"✅ Added attachment_path to parameters: {action.parameters.get('attachment_path')}")
                    else:
                        logger.error(f"File does not exist: {presentation_path}")
                        # Try with small delay in case file system is slow
                        import time
                        time.sleep(0.5)
                        if os.path.exists(presentation_path):
                            logger.info(f"File found after delay: {presentation_path}")
                            action.parameters["attachment_path"] = presentation_path
                        else:
                            logger.error(f"❌ File still not found after delay: {presentation_path}")
                    # Remove the flag parameter before sending to tool
                    action.parameters.pop("use_presentation_attachment", None)
                else:
                    logger.warning("⚠️ Decision layer requested presentation attachment but none found in artifacts")
            else:
                logger.info("ℹ️ No use_presentation_attachment flag found - email will be sent without attachment")
        
        # Execute MCP tool and add action_type to metadata
        result = await self.tool_manager.execute_tool(tool_name, action.parameters)
        result.metadata["action_type"] = action.action_type
        return result
    
    def _check_dependencies(self, action, completed_results: List[ActionResult]) -> bool:
        """Check if action dependencies are satisfied"""
        if not action.depends_on:
            return True
        
        completed_actions = {r.metadata.get("action_type") for r in completed_results 
                           if r.status == ActionStatus.SUCCESS}
        
        return all(dep in completed_actions for dep in action.depends_on)
    
    def _extract_artifacts(self, action, result: ActionResult):
        """Extract and store artifacts from successful action execution"""
        
        # Extract file paths from tool outputs
        if result.tool_outputs:
            for output in result.tool_outputs:
                if "ABSOLUTE_PATH:" in output:
                    # Extract path after ABSOLUTE_PATH: marker
                    path_part = output.split("ABSOLUTE_PATH:")[-1].strip()
                    # Remove any trailing quotes, newlines, or JSON garbage
                    import re
                    # Extract just the file path (ends with common extensions)
                    match = re.search(r'([A-Za-z]:[^\s"\']+\.(?:pptx|pdf|docx|xlsx|txt))', path_part)
                    if match:
                        path = match.group(1)
                        # Clean up any escaped backslashes
                        path = path.replace('\\\\', '\\')
                        self.session_artifacts[f"{action.action_type}_result"] = path
                        logger.info(f"✅ Extracted artifact path: {action.action_type}_result = {path}")
                    else:
                        logger.warning(f"⚠️ Could not extract valid file path from: {path_part[:100]}")
                elif "saved" in output.lower() and (".pptx" in output or ".pdf" in output):
                    # Try to extract file path from save messages
                    words = output.split()
                    for word in words:
                        if word.endswith(('.pptx', '.pdf', '.docx')):
                            self.session_artifacts[f"{action.action_type}_result"] = word
                            logger.info(f"Extracted artifact path from message: {action.action_type}_result = {word}")
        
        # Store action results
        if action.action_type == "solve_equation" and result.tool_outputs:
            self.session_artifacts["last_math_solution"] = result.tool_outputs[0]
    
    def _get_previous_result(self, action, index: int) -> ActionResult:
        """Handle getting previous results from session artifacts"""
        
        result_type = action.parameters.get("result_type", "last_result")
        
        if result_type in self.session_artifacts:
            return ActionResult(
                action_id=f"action_{index}",
                status=ActionStatus.SUCCESS,
                result_data=self.session_artifacts[result_type],
                tool_outputs=[self.session_artifacts[result_type]],
                metadata={}
            )
        else:
            return ActionResult(
                action_id=f"action_{index}",
                status=ActionStatus.FAILED,
                error_message=f"No previous result found for: {result_type}",
                metadata={}
            )
    
    def _clarify_intent(self, action, index: int) -> ActionResult:
        """Handle intent clarification requests"""
        
        clarification = action.parameters.get("user_input", "Please clarify your request")
        
        return ActionResult(
            action_id=f"action_{index}",
            status=ActionStatus.SUCCESS,
            result_data="clarification_requested",
            tool_outputs=[f"CLARIFICATION_NEEDED: {clarification}"],
            metadata={}
        )
    
    async def _add_slide_content(self, action, index: int) -> ActionResult:
        """Handle adding content to a slide using draw_rectangle_with_text"""
        
        # Extract parameters
        title = action.parameters.get("title", "")
        content = action.parameters.get("content", "")
        font_name = action.parameters.get("font_name", "Arial")
        font_size = action.parameters.get("font_size", 18)
        background_color = action.parameters.get("background_color", "#FFFFFF")
        
        # Check if there's a math solution in session artifacts and inject it into content
        logger.info(f"Session artifacts keys: {list(self.session_artifacts.keys())}")
        if "last_math_solution" in self.session_artifacts:
            math_solution = self.session_artifacts["last_math_solution"]
            logger.info(f"Found math solution in artifacts: {math_solution[:100] if len(math_solution) > 100 else math_solution}")
            # Always append the solution if it's not already in the content
            if math_solution not in content:
                logger.info("Injecting math solution into slide content")
                content = f"{content}\n\nSolution:\n{math_solution}"
            else:
                logger.info("Math solution already present in content")
        else:
            logger.info("No math solution found in session artifacts")
        
        # Combine title and content
        full_text = f"{title}\n\n{content}" if content else title
        
        # Use draw_rectangle_with_text to add content to the slide
        params = {
            "left": 50,    # Position from left
            "top": 100,    # Position from top  
            "width": 600,  # Width of text box
            "height": 400, # Height of text box
            "text": full_text,
            "font_name": font_name,
            "font_size": font_size,
            "background_color": background_color
        }
        
        return await self.tool_manager.execute_tool("draw_rectangle_with_text", params)
    
    def _generate_final_output(self, action_plan, report: ExecutionReport) -> str:
        """Generate final output message based on execution results"""
        
        if report.failed_actions == 0:
            return f"✅ Action plan completed successfully! Executed {report.successful_actions} actions in {report.execution_time:.1f}s"
        elif report.successful_actions > 0:
            return f"⚠️ Action plan partially completed. {report.successful_actions} successful, {report.failed_actions} failed."
        else:
            return f"❌ Action plan execution failed. No actions completed successfully."

__all__ = ['ActionLayer', 'ActionError', 'ActionResult', 'ExecutionReport']