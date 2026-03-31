from typing import Dict, Any, List, Optional
from crewai import Agent
from crewai.tools import BaseTool
from utils import get_verbose_flag, create_crewai_llm, get_agent_llm_config
from providers.local_provider import DefaultLocalProvider


class ProviderFallbackMixin:
    """Shared provider-aware fallback behavior for observability agents."""

    def _build_runtime_context(self, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        merged = dict(getattr(self, 'runtime_context', {}) or {})
        if context:
            merged.update(context)
        return merged

    def fetch_metrics_with_fallback(self, provider=None, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        merged_context = self._build_runtime_context(context)
        if provider is not None:
            try:
                provider_metrics = provider.fetch_metrics(merged_context) or {}
                if provider_metrics.get("records"):
                    provider_metrics.setdefault("fallback_used", False)
                    return provider_metrics
            except Exception as exc:
                merged_context["provider_metrics_error"] = str(exc)

        fallback = DefaultLocalProvider(self.config).fetch_metrics(merged_context)
        fallback["fallback_used"] = True
        return fallback

    def fetch_traces_with_fallback(self, provider=None, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        merged_context = self._build_runtime_context(context)
        if provider is not None:
            try:
                provider_traces = provider.fetch_traces(merged_context) or {}
                if provider_traces.get("records"):
                    provider_traces.setdefault("fallback_used", False)
                    return provider_traces
            except Exception as exc:
                merged_context["provider_trace_error"] = str(exc)

        fallback = DefaultLocalProvider(self.config).fetch_traces(merged_context)
        fallback["fallback_used"] = True
        return fallback


class MetricsAgent(ProviderFallbackMixin):
    """Agent that queries metrics from Prometheus."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.runtime_context = getattr(config, 'runtime_context', {}) if hasattr(config, 'runtime_context') else config.get("runtime_context", {}) if hasattr(config, 'get') else {}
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
            Prefer provider-backed metrics in the runtime alert context when they are available.
            Otherwise use the existing Prometheus/New Relic/Datadog/CloudWatch tools.
            Identify spikes in CPU, Memory, latency, or HTTP 5xx error rates.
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

class TraceAgent(ProviderFallbackMixin):
    """Agent that analyzes distributed traces from Jaeger/OpenTelemetry."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.runtime_context = getattr(config, 'runtime_context', {}) if hasattr(config, 'runtime_context') else config.get("runtime_context", {}) if hasattr(config, 'get') else {}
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
            Prefer provider-backed traces in the runtime alert context when they are available.
            Otherwise use the existing Jaeger/OpenTelemetry tools.
            Identify slow spans and services returning 5xx within a trace.
            Provide a summary of the trace evidence.
            """


        )
