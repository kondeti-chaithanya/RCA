import os
import re
import json
import logging
from typing import Dict, Any, List, Optional

from crewai import Crew, Task, Agent, Process
from crewai.tools import tool

from agents.question_analyzer_agent import QuestionAnalyzerAgent
from agents.log_agent import LogAgent
from agents.code_agent import CodeAgent
from agents.root_cause_agent import RootCauseAgent
from agents.planner_agent import PlannerAgent
from agents.observability_agents import MetricsAgent, KubernetesAgent, TraceAgent

from tools.log_tools import create_enhanced_grep_logs_tool, create_enhanced_filter_logs_tool, create_enhanced_extract_stack_traces_tool, create_error_pattern_analysis_tool, create_intelligent_error_analysis_tool
from tools.code_tools import create_find_api_handlers_tool, create_find_dependencies_tool, create_find_error_handlers_tool, create_directory_language_analyzer_tool, create_smart_multilang_search_tool, create_error_pattern_analyzer_tool
from tools.flowchart_tool import create_error_flowchart_tool, create_system_flowchart_tool, create_decision_flowchart_tool, create_sequence_flowchart_tool, create_debugging_storyboard_tool, create_clean_mermaid_tool, create_comprehensive_debugging_flowchart_tool
from tools.observability_tools import create_prometheus_tools, create_kubernetes_tools, create_trace_tools
from tools.enterprise_tools import (
    create_cloudwatch_tools,
    create_newrelic_tools,
    create_datadog_tools,
    create_custom_api_tools,
    create_unified_log_tool,
    create_unified_trace_tool
)
from utils import set_crewai_env_vars, get_env_var_name_for_provider, get_verbose_flag

logger = logging.getLogger(__name__)

class DebuggerCrew:
    """Main class for orchestrating the multi-agent debugger crew."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the DebuggerCrew.
        
        Args:
            config: Configuration dictionary with model settings, log paths, and code path
        """
        self.config = config
        # Handle both dict and DebuggerConfig objects
        if hasattr(config, 'log_paths'):
            self.log_paths = config.log_paths
        else:
            self.log_paths = config.get("log_paths", [])
        
        # Get provider and set environment variables
        if hasattr(config, 'llm'):
            provider = config.llm.provider
            api_key = config.llm.api_key if hasattr(config.llm, 'api_key') else None
        else:
            provider = config.get("llm", {}).get("provider", "openai")
            api_key = config.get("llm", {}).get("api_key")
        
        # Set environment variable for API key
        if api_key:
            env_var_name = get_env_var_name_for_provider(provider, "api_key")
            if env_var_name:
                os.environ[env_var_name] = api_key
        
        # Set CrewAI environment variables for memory
        set_crewai_env_vars(provider, api_key)
        
        # Initialize agents
        self.question_analyzer = QuestionAnalyzerAgent(config)
        self.log_agent = LogAgent(config)
        self.code_agent = CodeAgent(config)
        self.root_cause_agent = RootCauseAgent(config)
        self.planner_agent_factory = PlannerAgent(config)
        self.metrics_agent_factory = MetricsAgent(config)
        self.kubernetes_agent_factory = KubernetesAgent(config)
        self.trace_agent_factory = TraceAgent(config)
        
        # Initialize tools
        self.log_tools = self._create_log_tools()
        self.code_tools = self._create_code_tools()
        self.flowchart_tools = self._create_flowchart_tools()
        self.obs_config = getattr(config, 'observability', {}).model_dump() if hasattr(config, 'observability') else {}
        self.prometheus_tools = create_prometheus_tools(self.obs_config)
        self.kubernetes_tools = create_kubernetes_tools(self.obs_config)
        # Multi-provider tracing support
        full_config_dict = config.model_dump() if hasattr(config, 'model_dump') else config
        self.trace_tools = create_unified_trace_tool(full_config_dict)
        
        # Enterprise Observability Tools
        self.aws_config = getattr(config, 'aws', {}).model_dump() if hasattr(config, 'aws') else {}
        self.newrelic_config = getattr(config, 'newrelic', {}).model_dump() if hasattr(config, 'newrelic') else {}
        self.datadog_config = getattr(config, 'datadog', {}).model_dump() if hasattr(config, 'datadog') else {}
        self.custom_api_config = getattr(config, 'custom_api', {}).model_dump() if hasattr(config, 'custom_api') else {}
        
        self.cloudwatch_tools = create_cloudwatch_tools(self.aws_config)
        self.newrelic_tools = create_newrelic_tools(self.newrelic_config)
        self.datadog_tools = create_datadog_tools(self.datadog_config)
        self.custom_api_tools = create_custom_api_tools(self.custom_api_config)
        
        # Unified dynamic log tool
        combined_obs_config = {
            'aws': self.aws_config,
            'newrelic': self.newrelic_config,
            'datadog': self.datadog_config
        }
        self.unified_log_tools = create_unified_log_tool(combined_obs_config)
        self.metrics_sources_text = self._describe_metrics_sources()
        self.trace_sources_text = self._describe_trace_sources()
        logger.info(
            "Observability sources configured | local_logs=%s prometheus=%s jaeger=%s aws_region=%s newrelic=%s datadog=%s custom_api=%s",
            bool(self.log_paths),
            bool(self.obs_config.get("prometheus_url")),
            bool(self.obs_config.get("jaeger_url")),
            self.aws_config.get("region"),
            bool(self.newrelic_config.get("api_key") and self.newrelic_config.get("account_id")),
            bool(self.datadog_config.get("api_key") and self.datadog_config.get("app_key")),
            bool(self.custom_api_config.get("base_url") and self.custom_api_config.get("api_key"))
        )
        
        # Create CrewAI agents with retry configuration
        try:
            self.question_analyzer_agent = self.question_analyzer.create_agent()
            self.log_agent_agent = self.log_agent.create_agent(
                tools=self.log_tools + self.flowchart_tools + self.unified_log_tools + self.custom_api_tools
            )
            self.code_agent_agent = self.code_agent.create_agent(tools=self.code_tools + self.flowchart_tools)
            self.root_cause_agent_agent = self.root_cause_agent.create_agent(tools=self.flowchart_tools)
            self.planner_agent = self.planner_agent_factory.create_agent()
            
            # Wired multiple metrics sources to MetricsAgent
            self.metrics_agent = self.metrics_agent_factory.create_agent(
                tools=self.prometheus_tools + self.newrelic_tools + self.datadog_tools + [t for t in self.cloudwatch_tools if "metric" in t.name] + self.custom_api_tools
            )
            
            # Wired CloudWatch, New Relic, and Datadog logs to LogAgent
            self.log_agent_agent = self.log_agent.create_agent(
                tools=self.log_tools + self.flowchart_tools + 
                      [t for t in self.cloudwatch_tools if "log" in t.name] + 
                      [t for t in self.newrelic_tools if "log" in t.name] +
                      [t for t in self.datadog_tools if "log" in t.name] +
                      self.custom_api_tools
            )
            
            self.kubernetes_agent = self.kubernetes_agent_factory.create_agent(tools=self.kubernetes_tools)
            self.trace_agent = self.trace_agent_factory.create_agent(tools=self.trace_tools)
        except Exception as e:
            print(f"ERROR: Failed to create agents: {e}")
            import traceback
            print("Full agent creation traceback:")
            print(traceback.format_exc())
            raise Exception(f"Agent creation failed: {e}")
        
        # Create crew
        self.crew = self._create_crew()
    def _create_flowchart_tools(self) -> List:
        """Create tools for flowchart generation."""
        return [
            create_error_flowchart_tool(),
            create_system_flowchart_tool(),
            create_decision_flowchart_tool(),
            create_sequence_flowchart_tool(),
            create_debugging_storyboard_tool(),
            create_clean_mermaid_tool(),
            create_comprehensive_debugging_flowchart_tool()
        ]
    
    def _create_log_tools(self) -> List:
        """Create tools for log analysis."""
        # Create agent config dict for tools with proper defaults
        agent_config = {
            'analysis_mode': getattr(self.config, 'analysis_mode', 'frequent'),
            'time_window_hours': getattr(self.config, 'time_window_hours', 24),
            'max_lines': getattr(self.config, 'max_lines', 10000),
            'code_path': getattr(self.config, 'code_path', None)
        }
        
        return [
            create_intelligent_error_analysis_tool(self.log_paths, agent_config),  # Primary tool
            create_enhanced_grep_logs_tool(self.log_paths, agent_config),          # Fallback
            create_enhanced_filter_logs_tool(self.log_paths, agent_config),        # Fallback
            create_enhanced_extract_stack_traces_tool(self.log_paths, agent_config), # Fallback
            create_error_pattern_analysis_tool(self.log_paths, agent_config),      # Fallback
        ]
    
    def _create_code_tools(self) -> List:
        """Create code analysis tools."""
        return [
            create_find_api_handlers_tool(""),  # Will be set dynamically based on log extraction
            create_find_dependencies_tool(""),  # Will be set dynamically based on log extraction
            create_find_error_handlers_tool(""),  # Will be set dynamically based on log extraction
            create_directory_language_analyzer_tool(""),  # Will be set dynamically based on log extraction
            create_smart_multilang_search_tool(""),  # Will be set dynamically based on log extraction
            create_error_pattern_analyzer_tool(""),  # Will be set dynamically based on log extraction
        ]
    
    def _create_crew(self) -> Crew:
        """Create and return a CrewAI crew.
        
        Returns:
            Crew: The configured CrewAI crew
        """
        # Get provider info for memory configuration
        if hasattr(self.config, 'llm'):
            provider = self.config.llm.provider.lower()
        elif isinstance(self.config, dict):
            provider = self.config.get("llm", {}).get("provider", "openai").lower()
        else:
            provider = "openai"
        
        # Get verbose flag from config
        verbose = get_verbose_flag(self.config)
        
        # Configure memory based on provider
        memory_config = {
            "memory": False,
            "cache": True
        }
        
        # Create crew with retry configuration
        crew = Crew(
            agents=[
                self.question_analyzer_agent,
                self.planner_agent,
                self.metrics_agent,
                self.kubernetes_agent,
                self.trace_agent,
                self.log_agent_agent,
                self.code_agent_agent,
                self.root_cause_agent_agent
            ],
            tasks=self._create_tasks(""),  # Placeholder, will be replaced in debug()
            verbose=verbose,
            process=Process.sequential,  # Use sequential process
            max_rpm=15,  # Maximum requests per minute
            max_iter=1,  # Reduced to 1 to prevent infinite loops
            **memory_config
        )
        
        return crew
    
    def debug(self, question: str) -> str:
        """Run the debugging process.
        
        Args:
            question: The debugging question to answer
            
        Returns:
            String containing the debugging result
        """
        # Initialize Phoenix monitoring if available
        phoenix_monitor = None
        try:
            from utils.phoenix_monitor import get_phoenix_monitor
            phoenix_monitor = get_phoenix_monitor()
        except ImportError:
            pass
        
        # Validate paths before starting
        validation_result = self._validate_paths()
        if validation_result:
            return validation_result

        # Create tasks
        tasks = self._create_tasks(question)
        self.crew.tasks = tasks
        self.crew.name = "DebuggerCrew"
        # Run the crew with Phoenix tracing
        print(f"Starting debugging process for question: {question}")
        print(f"Phoenix monitoring enabled: {phoenix_monitor and phoenix_monitor.enabled}")
        if phoenix_monitor and phoenix_monitor.enabled:
            with phoenix_monitor.trace_crew_execution("DebuggerCrew", question):
                try:
                    result = self.crew.kickoff()
                except Exception as e:
                    if self._is_llm_auth_error(e):
                        return self._build_observability_fallback_report(question, e)
                    import traceback
                    print(f"ERROR: Exception during CrewAI kickoff: {e}")
                    print(traceback.format_exc())
                    raise
        else:
            # Run without Phoenix tracing
            try:
                result = self.crew.kickoff()
            except Exception as e:
                if self._is_llm_auth_error(e):
                    return self._build_observability_fallback_report(question, e)
                import traceback
                print(f"ERROR: Exception during CrewAI kickoff: {e}")
                print(traceback.format_exc())
                raise
        
        # Determine final result string
        final_result = (
            result.raw_output if hasattr(result, 'raw_output')
            else result if isinstance(result, str)
            else str(result)
        )

        return final_result

    def _is_llm_auth_error(self, err: Exception) -> bool:
        """Detect LLM-provider failures so we can still return telemetry-based RCA output."""
        msg = str(err).lower()
        return any(token in msg for token in [
            "invalid_api_key",
            "incorrect api key",
            "authenticationerror",
            "autherror",
            "error code: 401",
            "status code 401",
            "unauthorized",
            "rate_limit",
            "rate limit",
            "429",
            "tool_use_failed",
            "failed to call a function",
            "invalid_request_error",
            "not_found",
            "model is not found",
            "call listmodels",
            "native provider not available",
            "error importing native provider"
        ])

    def _extract_service_from_question(self, question: str) -> str:
        """Extract service from alert question string."""
        match = re.search(r"Service:\s*([^.\n]+)", question, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return "unknown-service"

    def _safe_tool_run(self, tool_obj, **kwargs) -> Any:
        """Run a CrewAI tool safely and always return serializable output."""
        try:
            result = tool_obj._run(**kwargs)
            return result if isinstance(result, (dict, list, str, int, float, bool, type(None))) else str(result)
        except Exception as e:
            return f"Tool execution failed: {e}"

    def _build_observability_fallback_report(self, question: str, err: Exception) -> str:
        """
        Build a degraded RCA output when LLM auth fails.
        Keeps webhook/cloudwatch telemetry flowing instead of hard-failing the incident.
        """
        service_name = self._extract_service_from_question(question)
        fallback = {
            "mode": "observability_fallback",
            "reason": "LLM execution failed; collected direct telemetry without agent reasoning.",
            "llm_error": str(err),
            "service": service_name,
            "evidence": {}
        }

        # Logs via unified provider routing (NR/DD/CW).
        if self.unified_log_tools:
            fallback["evidence"]["logs"] = self._safe_tool_run(
                self.unified_log_tools[0],
                service_name=service_name,
                query='ERROR OR Exception OR "5xx"',
                limit=30
            )
        else:
            fallback["evidence"]["logs"] = "Unified log tool not configured."

        # Traces via unified trace routing.
        if self.trace_tools:
            fallback["evidence"]["traces"] = self._safe_tool_run(
                self.trace_tools[0],
                service_name=service_name,
                operation="",
                limit=10
            )
        else:
            fallback["evidence"]["traces"] = "Trace tool not configured."

        # CloudWatch metric snapshot when AWS is configured.
        has_aws = bool(self.aws_config.get("region"))
        if has_aws and self.cloudwatch_tools:
            metric_tool = next((t for t in self.cloudwatch_tools if "metric" in t.name), None)
            if metric_tool:
                fallback["evidence"]["cloudwatch_metrics"] = self._safe_tool_run(
                    metric_tool,
                    metric_name="Errors",
                    namespace="AWS/Lambda",
                    dimensions=[f"FunctionName={service_name}"]
                )
        else:
            fallback["evidence"]["cloudwatch_metrics"] = "CloudWatch tool not configured."

        logger.error("RCA ran in observability fallback mode due to LLM auth error: %s", err)
        return json.dumps(fallback, indent=2)
    
    def _validate_paths(self) -> str:
        """Validate that required paths exist and are accessible."""
        issues = []
        
        # Check if remote observability is enabled (AWS, New Relic, Datadog, Custom API or Jaeger/Prometheus)
        is_remote_enabled = False
        if hasattr(self.config, 'aws') and self.config.aws.region: is_remote_enabled = True
        elif hasattr(self.config, 'newrelic') and self.config.newrelic.api_key: is_remote_enabled = True
        elif hasattr(self.config, 'datadog') and self.config.datadog.api_key: is_remote_enabled = True
        elif hasattr(self.config, 'custom_api') and self.config.custom_api.api_key: is_remote_enabled = True
        elif hasattr(self.config, 'observability') and (
            self.config.observability.prometheus_url or self.config.observability.jaeger_url
        ): is_remote_enabled = True
        elif isinstance(self.config, dict):
            if self.config.get("aws", {}).get("region"): is_remote_enabled = True
            elif self.config.get("newrelic", {}).get("api_key"): is_remote_enabled = True
            elif self.config.get("datadog", {}).get("api_key"): is_remote_enabled = True
            elif self.config.get("custom_api", {}).get("api_key"): is_remote_enabled = True
            elif self.config.get("observability", {}).get("prometheus_url") or self.config.get("observability", {}).get("jaeger_url"):
                is_remote_enabled = True

        # Check log paths
        if not self.log_paths:
            if not is_remote_enabled:
                issues.append("❌ No log paths configured")
            else:
                # If remote is enabled, we don't strictly NEED local logs
                pass
        else:
            valid_log_paths = []
            for log_path in self.log_paths:
                if os.path.exists(log_path):
                    valid_log_paths.append(log_path)
                else:
                    # Only treat missing paths as issues if remote isn't there to back us up
                    if not is_remote_enabled:
                        issues.append(f"❌ Log path does not exist: {log_path}")
            
            if not valid_log_paths and not is_remote_enabled:
                issues.append("❌ No valid log files found - cannot perform log analysis")
            
            # Only check for error strings if we actually have local logs
            if valid_log_paths:
                has_errors = self._check_logs_for_errors(valid_log_paths)
                if not has_errors and not is_remote_enabled:
                    issues.append("❌ No errors found in log files - nothing to analyze")
        
        # Check code_path if configured
        code_path = getattr(self.config, 'code_path', None)
        if code_path:
            if not os.path.exists(code_path):
                issues.append(f"❌ Code path does not exist: {code_path}")
            elif not (os.path.isdir(code_path) or os.path.isfile(code_path)):
                issues.append(f"❌ Code path is not a valid file or directory: {code_path}")
        
        if issues:
            return f"""
🚨 CONFIGURATION VALIDATION FAILED

The following issues prevent debugging from proceeding:

{chr(10).join(issues)}

📋 REQUIRED ACTIONS:
1. Update your config.yaml with valid log paths and code_path
2. Ensure log files and code directory exist and are readable
3. Run the debugger again

Example valid configuration:
```yaml
log_paths:
  - /var/log/myapp/app.log
  - /var/log/nginx/access.log
code_path: "/path/to/your/source/code"  # Optional: restrict code analysis to this path
```
"""
        
        return None
    
    def _check_logs_for_errors(self, log_paths: List[str]) -> bool:
        """Check if log files actually contain error entries.
        
        Args:
            log_paths: List of valid log file paths
            
        Returns:
            bool: True if errors found, False if no errors
        """
        error_indicators = [
            'error', 'ERROR', 'Error',
            'exception', 'Exception', 'EXCEPTION',
            'traceback', 'Traceback', 'TRACEBACK',
            'failed', 'Failed', 'FAILED',
            'failure', 'Failure', 'FAILURE',
            'panic', 'PANIC', 'Panic',
            'fatal', 'Fatal', 'FATAL',
            'critical', 'Critical', 'CRITICAL',
            'null pointer', 'NullPointer', 'nullpointer'
        ]
        
        for log_path in log_paths[:3]:  # Check first 3 log files to avoid long delays
            try:
                with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                    # Read last 1000 lines for recent errors
                    lines = f.readlines()
                    recent_lines = lines[-1000:] if len(lines) > 1000 else lines
                    
                    for line in recent_lines:
                        if any(indicator in line for indicator in error_indicators):
                            return True
                            
            except Exception:
                continue  # Skip files that can't be read
        
        return False

    def _describe_metrics_sources(self) -> str:
        sources = []
        if self.prometheus_tools:
            sources.append("Prometheus")
        if self.newrelic_config.get("api_key") and self.newrelic_config.get("account_id"):
            sources.append("New Relic")
        if self.datadog_config.get("api_key") and self.datadog_config.get("app_key"):
            sources.append("Datadog")
        if self.aws_config.get("region"):
            sources.append("CloudWatch Metrics")
        if self.custom_api_config.get("base_url") and self.custom_api_config.get("api_key"):
            sources.append("custom metrics APIs")
        return ", ".join(sources) if sources else "no configured metrics providers"

    def _describe_trace_sources(self) -> str:
        sources = []
        if self.newrelic_config.get("api_key") and self.newrelic_config.get("account_id"):
            sources.append("New Relic")
        if self.datadog_config.get("api_key"):
            sources.append("Datadog")
        if self.aws_config.get("region"):
            sources.append("AWS X-Ray")
        if self.obs_config.get("jaeger_url"):
            sources.append("Jaeger")
        if self.custom_api_config.get("base_url") and self.custom_api_config.get("api_key"):
            sources.append("custom tracing APIs")
        return ", ".join(sources) if sources else "no configured trace providers"
    
    def _create_tasks(self, question: str) -> List[Task]:
        """Create tasks for the crew based on the question.
        
        Args:
            question: The debugging question to answer
            
        Returns:
            List of tasks for the crew
        """
        from crewai import Task
        
        # Task 1: Question Analysis
        question_task = Task(
            description=f"""
            SYSTEM INSTRUCTION: You are a multi-agent system designed to debug application issues.
            TASK: Break the user's question into clear tasks for investigation.
            USER QUESTION: '{question}'
            """,
            agent=self.question_analyzer_agent,
            expected_output="Structured JSON with error classification and initial analysis tasks"
        )

        # Task 2: Planning
        planning_task = Task(
            description="""
            Analyze the error classification and determine which observability agents should be run.
            Evaluate if Metrics (Prometheus) or Kubernetes analysis is required based on the alert type.
            """,
            agent=self.planner_agent,
            expected_output="Investigation plan with selected agents and focus areas",
            context=[question_task]
        )

        # Task 3: Metrics Analysis (Conditional)
        metrics_task = Task(
            description=f"""
            If the planning task identifies resource or performance issues, query only the configured metrics tools.
            Available metrics sources: {self.metrics_sources_text}.
            Do not mention or call Prometheus unless a Prometheus tool is actually provided.
            Analyze CPU, memory, latency, and error-rate trends using the available tools only.
            """,
            agent=self.metrics_agent,
            expected_output="Metrics evidence summary from the configured metrics providers",
            context=[planning_task]
        )

        # Task 4: Kubernetes Analysis (Conditional)
        kubernetes_task = None
        if self.kubernetes_tools:
            kubernetes_task = Task(
                description="""
                If the planning task identifies cluster or pod issues, check Kubernetes pod status and events.
                Identify restarts, CrashLoopBackOffs, or OOMKilled events.
                """,
                agent=self.kubernetes_agent,
                expected_output="Kubernetes evidence summary from cluster inspection",
                context=[planning_task]
            )

        # Task 5: Trace Analysis (Conditional)
        trace_task = Task(
            description=f"""
            If the planning task identifies latency or cross-service errors, query only the configured trace tools.
            Available trace sources: {self.trace_sources_text}.
            Identify slow spans, service faults, or erroring upstream dependencies using the available tools only.
            """,
            agent=self.trace_agent,
            expected_output="Distributed trace evidence summary from the configured trace providers",
            context=[planning_task]
        )
        
        # Task 6: Log Analysis
        log_context = [question_task, planning_task, metrics_task, trace_task]
        if kubernetes_task:
            log_context.append(kubernetes_task)

        log_task = Task(
            description=f"""
            Analyze logs to extract code paths, line numbers, and function names.
            Focus on search terms identified by previous tasks.
            """,
            agent=self.log_agent_agent,
            expected_output="Structured JSON with log analysis and code analysis decision",
            context=log_context
        )
        
        # Task 7: Code Analysis
        code_task = Task(
            description="""
            Analyze specific files and line numbers extracted from logs to identify the root cause in source code.
            """,
            agent=self.code_agent_agent,
            expected_output="Structured JSON with targeted code analysis",
            context=[log_task]
        )
        
        # Task 8: Root Cause Analysis (Final Synthesis)
        root_context = [question_task, metrics_task, trace_task, log_task, code_task]
        if kubernetes_task:
            root_context.append(kubernetes_task)

        root_cause_task = Task(
            description="""
            Synthesize findings from Logs, Metrics, Kubernetes, Traces, and Code analysis.
            Determine the definitive root cause and provide actionable solutions.
            """,
            agent=self.root_cause_agent_agent,
            expected_output="Structured JSON with root cause analysis, solutions, and flowcharts",
            context=root_context
        )

        tasks = [question_task, planning_task, metrics_task]
        if kubernetes_task:
            tasks.append(kubernetes_task)
        tasks.append(trace_task)
        tasks.extend([log_task, code_task, root_cause_task])
        return tasks
 
