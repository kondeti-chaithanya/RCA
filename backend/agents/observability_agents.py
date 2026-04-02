from typing import Dict, Any, List
from crewai import Agent
from crewai.tools import BaseTool
from utils import get_verbose_flag, create_crewai_llm, get_agent_llm_config

class MetricsAgent:
    """Agent that queries metrics from configured observability providers."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        if hasattr(config, 'llm'):
            self.llm_config = config.llm
        else:
            self.llm_config = config.get("llm", {})
        
    def create_agent(self, tools: List[BaseTool] = None) -> Agent:
        provider, model, temperature, api_key, api_base, additional_params = get_agent_llm_config(self.llm_config)
        verbose = get_verbose_flag(self.config)
        
        llm = create_crewai_llm(provider, model, temperature, api_key, api_base, additional_params)
        
        return Agent(
            role="Metrics Analyst",
            goal="Query configured metrics providers to find performance anomalies and error rates",
            backstory="""You are an expert at telemetry systems including CloudWatch Metrics, New Relic, Datadog, and Prometheus.
            You can compare CPU, memory, latency, and error rate signals across providers to identify whether an issue is resource-driven,
            traffic-driven, or caused by an upstream dependency.""",


            verbose=verbose,
            allow_delegation=False,
            tools=tools or [],
            llm=llm,
            max_iter=3,
            memory=False,
            instructions="""
            Use only the metrics tools provided in this request.
            Identify spikes in CPU, Memory, or HTTP 5xx error rates.
            Return a structured summary of the metrics evidence.
            """
        )

class KubernetesAgent:
    """Agent that checks Kubernetes cluster state."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        if hasattr(config, 'llm'):
            self.llm_config = config.llm
        else:
            self.llm_config = config.get("llm", {})
        
    def create_agent(self, tools: List[BaseTool] = None) -> Agent:
        provider, model, temperature, api_key, api_base, additional_params = get_agent_llm_config(self.llm_config)
        verbose = get_verbose_flag(self.config)
        
        llm = create_crewai_llm(provider, model, temperature, api_key, api_base, additional_params)
        
        return Agent(
            role="Kubernetes Specialist",
            goal="Inspect K8s pod status, events, and lifecycle changes",
            backstory="""You are a Kubernetes wizard. You know how to find CrashLoopBackOffs, OOMKilled events, 
            and failed deployments by checking pod statuses and cluster events.""",
            verbose=verbose,
            allow_delegation=False,
            tools=tools or [],
            llm=llm,
            max_iter=3,
            memory=False,
            instructions="""
            Use your tools to check pod states and events in the relevant namespace.
            Identify if pods are restarting or if there are cluster-level failures.
            """
        )

class TraceAgent:
    """Agent that analyzes distributed traces from Jaeger/OpenTelemetry."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        if hasattr(config, 'llm'):
            self.llm_config = config.llm
        else:
            self.llm_config = config.get("llm", {})
        
    def create_agent(self, tools: List[BaseTool] = None) -> Agent:
        provider, model, temperature, api_key, api_base, additional_params = get_agent_llm_config(self.llm_config)
        verbose = get_verbose_flag(self.config)
        
        llm = create_crewai_llm(provider, model, temperature, api_key, api_base, additional_params)
        
        return Agent(
            role="Distributed Tracing Expert",
            goal="Analyze traces to find latency bottlenecks and cross-service errors",
            backstory="""You are a master of distributed tracing. You can navigate complex trace trees 
            to identify which specific service or database call is causing high latency or returning errors.""",
            verbose=verbose,
            allow_delegation=False,
            tools=tools or [],
            llm=llm,
            max_iter=3,
            memory=False,
            instructions="""
            Use your tools to query distributed traces from the available monitoring provider.
            Identify slow spans, services returning errors (5xx), and cross-service latency bottlenecks.
            Provide a structured summary of the trace evidence.
            """


        )
