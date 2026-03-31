from typing import Dict, Any, List
from crewai import Agent
from crewai.tools import BaseTool
from utils import get_verbose_flag, create_crewai_llm, get_agent_llm_config

class MetricsAgent:
    """Agent that queries metrics from Prometheus."""
    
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
            goal="Query Prometheus, NewRelic, and CloudWatch to find performance anomalies and error rates",
            backstory="""You are an expert at PromQL, NRQL, and CloudWatch Metrics. You can query CPU, memory, latency, and error rate metrics 
             across different platforms to identify if an anomaly is resource-driven or traffic-driven.""",


            verbose=verbose,
            allow_delegation=False,
            tools=tools or [],
            llm=llm,
            max_iter=3,
            memory=False,
            instructions="""
            Use your tools to query Prometheus metrics. 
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
<<<<<<< HEAD
    """Agent that analyzes distributed traces from OpenTelemetry."""
=======
    """Agent that analyzes distributed traces from Jaeger/OpenTelemetry."""
>>>>>>> parent of ae412f6 (updated with providers/for real telemetry)
    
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
<<<<<<< HEAD
            Use your tools to query distributed traces from the available monitoring provider.
            Identify slow spans, services returning errors (5xx), and cross-service latency bottlenecks.
            Provide a structured summary of the trace evidence.
=======
            Use your tools to query Jaeger traces.
            Identify slow spans and services returning 5xx within a trace.
            Provide a summary of the trace evidence.
>>>>>>> parent of ae412f6 (updated with providers/for real telemetry)
            """


        )
