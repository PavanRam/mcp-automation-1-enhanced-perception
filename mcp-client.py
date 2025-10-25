#!/usr/bin/env python3
"""
Enhanced MCP Client with Four-Layer Cognitive Architecture
- Perception Layer: Query analysis & intent recognition
- Memory Layer: Context & preference management  
- Decision Layer: Action planning & tool selection
- Action Layer: MCP tool execution & result handling
"""

import os
import asyncio
import sys
import uuid
from pathlib import Path
from dotenv import load_dotenv
import structlog

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Import structured logging configuration
from logger_config import configure_structlog, get_logger

# Configure structlog (development mode with colorized console output)
configure_structlog(
    log_level=os.getenv("LOG_LEVEL", "INFO"),
    json_logs=False,  # Set to True for production JSON logs
    log_file="logs/cognitive_agent.json"
)

# Import enhanced cognitive architecture
from cognitive_layers.perception import PerceptionLayer
from cognitive_layers.memory import MemoryLayer  
from cognitive_layers.decision import DecisionLayer
from cognitive_layers.action import ActionLayer, ActionResult, ExecutionReport
from models import UserInput, ActionStatus

# Load environment configuration
load_dotenv()

# Environment variables
GMAIL_CREDS_PATH = os.getenv("GMAIL_CREDS_PATH", "credentials.json")
GMAIL_TOKEN_PATH = os.getenv("GMAIL_TOKEN_PATH", "token.json")

class CognitiveArchitectureClient:
    """Enhanced MCP Client using four-layer cognitive architecture"""
    
    def __init__(self):
        # Generate session ID for this client instance
        self.session_id = str(uuid.uuid4())
        
        # Get logger with session context
        self.logger = get_logger('cognitive_client', session_id=self.session_id)
        
        self.logger.info(
            "client_initialized",
            stage="initialization",
            component="cognitive_client"
        )
        
        # Initialize cognitive layers with session context
        self.perception = PerceptionLayer(session_id=self.session_id)
        self.memory = MemoryLayer()
        self.decision = DecisionLayer()
        self.action = ActionLayer()
        
        print("[CLIENT] ✅ Four-layer cognitive architecture initialized")
        print("[CLIENT] 🧠 Layers: Perception → Memory → Decision → Action")
    
    async def process_user_request(self, query: str) -> ExecutionReport:
        """
        Process user request through complete cognitive pipeline
        
        Args:
            query: User input query
            
        Returns:
            ActionResult with execution details and outputs
        """
        # Create trace ID for this request
        trace_id = str(uuid.uuid4())
        logger = self.logger.bind(trace_id=trace_id)
        
        try:
            print(f"\n[CLIENT] 📝 Processing user query: '{query}'")
            
            logger.info(
                "request_started",
                stage="user_input",
                query=query[:200],
                query_length=len(query)
            )
            
            # Phase 1: Perception - Parse and understand user intent
            print("[CLIENT] 🔍 Phase 1: Perception Layer - Analyzing query...")
            logger.info(
                "perception_phase_started",
                stage="perception",
                component="perception_layer"
            )
            
            user_input = UserInput(query=query, user_id="default_user", session_id=self.session_id)
            perception_result = await self.perception.perceive(user_input)
            
            logger.info(
                "perception_phase_completed",
                stage="perception",
                primary_intent=perception_result.primary_intent.value,
                entity_count=len(perception_result.entities),
                confidence=perception_result.confidence
            )
            
            print(f"[CLIENT] ✅ Perceived intent: {perception_result.primary_intent}")
            print(f"[CLIENT] ✅ Detected entities: {len(perception_result.entities)}")
            
            # Phase 2: Memory - Retrieve context and update preferences  
            print("[CLIENT] 💾 Phase 2: Memory Layer - Retrieving context...")
            logger.info(
                "memory_retrieval_started",
                stage="memory",
                component="memory_layer"
            )
            
            user_prefs = await self.memory.get_preferences(user_id="default_user")
            session_context = await self.memory.get_session_context()
            prefs_dict = (
                user_prefs.model_dump() if hasattr(user_prefs, "model_dump") else dict(user_prefs)
            )
            
            logger.info(
                "user_preferences_retrieved",
                stage="memory",
                preference_count=len(prefs_dict),
                context_items=len(session_context),
                preferences=list(prefs_dict.keys())
            )
            
            print(f"[CLIENT] ✅ Preferences loaded: {len(prefs_dict)} items | Session context items: {len(session_context)}")
            
            # Phase 3: Decision - Plan actions based on intent and context
            print("[CLIENT] 🤔 Phase 3: Decision Layer - Planning actions...")
            logger.info(
                "decision_phase_started",
                stage="decisioning",
                component="decision_layer",
                intent=perception_result.primary_intent.value,
                available_context=list(prefs_dict.keys())
            )
            
            action_plan = await self.decision.decide(perception_result, prefs_dict, session_context)
            
            logger.info(
                "llm_output_received",
                stage="decisioning",
                action_count=len(action_plan.actions),
                actions=[{
                    "type": action.action_type,
                    "tool": action.tool_name,
                    "priority": action.priority
                } for action in action_plan.actions]
            )
            
            print(f"[CLIENT] ✅ Planned {len(action_plan.actions)} actions:")
            for i, action in enumerate(action_plan.actions, 1):
                print(f"[CLIENT]    {i}. {action.action_type} → {action.tool_name}")
            
            # Phase 4: Action - Execute the planned actions
            print("[CLIENT] ⚡ Phase 4: Action Layer - Executing actions...")
            logger.info(
                "action_execution_started",
                stage="action",
                component="action_layer",
                action_count=len(action_plan.actions)
            )
            
            execution_report = await self.action.execute(action_plan)
            
            logger.info(
                "action_execution_completed",
                stage="action",
                successful_actions=execution_report.successful_actions,
                failed_actions=execution_report.failed_actions,
                total_actions=execution_report.total_actions,
                execution_time_ms=execution_report.execution_time * 1000
            )
            
            # Store results in memory
            # Prepare status and outputs from execution report
            derived_status = (
                ActionStatus.SUCCESS
                if execution_report.failed_actions == 0 and execution_report.successful_actions > 0
                else ActionStatus.FAILED if execution_report.failed_actions > 0 else ActionStatus.SKIPPED
            )

            all_outputs = []
            for res in execution_report.results:
                if res.tool_outputs:
                    all_outputs.extend(res.tool_outputs)

            response_summary = "; ".join(all_outputs) if all_outputs else (execution_report.final_output or derived_status.value)
            
            logger.info(
                "response_generated",
                stage="response",
                status=derived_status.value,
                output_count=len(all_outputs)
            )
            
            await self.memory.add_conversation_entry(
                user_input=query,
                system_response=response_summary,
                success=(derived_status == ActionStatus.SUCCESS),
                user_id="default_user"
            )
            
            logger.info(
                "final_output_sent",
                stage="final_output",
                status=derived_status.value,
                success=(derived_status == ActionStatus.SUCCESS)
            )
            
            print(f"[CLIENT] 🎯 Execution completed with status: {derived_status.name}")
            if derived_status == ActionStatus.SUCCESS:
                print(f"[CLIENT] ✅ Success! Results:")
                for output in all_outputs:
                    print(f"[CLIENT]    📄 {output}")
            else:
                print(f"[CLIENT] ❌ Execution issues encountered. Failed actions: {execution_report.failed_actions}")
            
            return execution_report
            
        except Exception as e:
            print(f"[CLIENT] 💥 Error in cognitive pipeline: {str(e)}")
            # Create a minimal failure report
            return ExecutionReport(
                total_actions=0,
                successful_actions=0,
                failed_actions=1,
                execution_time=0.0,
                results=[ActionResult(action_id="error", status=ActionStatus.FAILED, tool_outputs=[f"Error: {str(e)}"], execution_time=0.0)]
            )
    
    async def run_interactive_session(self):
        """Run an interactive session with the user"""
        print("\n" + "="*80)
        print("🧠 Enhanced MCP Client - Four-Layer Cognitive Architecture")
        print("="*80)
        print("Available capabilities:")
        print("• 📊 Mathematical problem solving")  
        print("• 📽️ PowerPoint presentation creation")
        print("• 📧 Gmail email sending")
        print("• 🔄 Multi-step workflow automation")
        print("• 💾 Context-aware conversation memory")
        print("\nType 'quit', 'exit', or 'bye' to end the session.")
        print("="*80)
        
        # Initialize MCP tool manager within a context manager that stays alive
        print("[CLIENT] 🔧 Initializing MCP tool manager...")
        print("[CLIENT] ⚠️  Note: MCP stdio cleanup warnings are expected (known anyio limitation)")
        try:
            await self.action.tool_manager.initialize()
            print(f"[CLIENT] ✅ MCP tool manager initialized ({len(self.action.tool_manager.sessions)} servers active)")
            print(f"[CLIENT] 🛠️  Available tools: {len(self.action.tool_manager.tools)}")
        except Exception as e:
            print(f"[CLIENT] ❌ Failed to initialize MCP servers: {str(e)}")
            print("[CLIENT] 💡 Please ensure MCP servers are available:")
            print("           - mcp-server.py (PowerPoint)")
            print("           - math_agent_server.py (Math)")
            print("           - gmail-server.py (Gmail)")
            raise
        
        session_count = 0
        
        try:
            while True:
                try:
                    # Get user input
                    query = input(f"\n[Session {session_count + 1}] 💬 Enter your request: ").strip()
                    
                    # Check for exit commands
                    if query.lower() in ['quit', 'exit', 'bye', 'q']:
                        print("[CLIENT] 👋 Goodbye! Session ended.")
                        break
                    
                    if not query:
                        print("[CLIENT] ⚠️  Please enter a valid request.")
                        continue
                    
                    session_count += 1
                    
                    # Process the request through cognitive architecture
                    report = await self.process_user_request(query)

                    # Derive status and outputs for display
                    final_status = (
                        ActionStatus.SUCCESS
                        if report.failed_actions == 0 and report.successful_actions > 0
                        else ActionStatus.FAILED if report.failed_actions > 0 else ActionStatus.SKIPPED
                    )
                    final_outputs = []
                    for res in report.results:
                        if res.tool_outputs:
                            final_outputs.extend(res.tool_outputs)

                    # Display final result
                    print(f"\n[CLIENT] 🏁 Final Result:")
                    if final_status == ActionStatus.SUCCESS:
                        print("[CLIENT] ✅ Task completed successfully!")
                    else:
                        print("[CLIENT] ❌ Task did not complete successfully.")
                    for output in final_outputs:
                        print(f"[CLIENT] � {output}")

                    print(f"[CLIENT] ⏱️  Execution time: {report.execution_time:.2f}s")
                    print("-" * 60)
                    
                except KeyboardInterrupt:
                    print("\n[CLIENT] 🛑 Session interrupted. Goodbye!")
                    break
                except Exception as e:
                    print(f"[CLIENT] 💥 Unexpected error: {str(e)}")
                    continue
        finally:
            # MCP stdio contexts will auto-cleanup when program exits
            # Attempting explicit cleanup causes cross-task context errors (anyio limitation)
            print("[CLIENT] 👋 Goodbye! Exiting gracefully...")
            pass


async def main():
    """Main entry point for the enhanced MCP client"""
    try:
        client = CognitiveArchitectureClient()
        await client.run_interactive_session()
    except Exception as e:
        print(f"[ERROR] 💥 Failed to start cognitive architecture client: {str(e)}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code or 0)
