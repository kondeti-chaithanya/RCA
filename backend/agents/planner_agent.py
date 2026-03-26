from typing import Dict, Any, List
from crewai import Agent
from crewai.tools import BaseTool
from utils import get_verbose_flag, create_crewai_llm, get_agent_llm_config

class PlannerAgent:
    """Agent that analyzes the alert and selects investigation agents."""
    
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
            role="Incident Response Planner",
            goal="Analyze monitoring alerts and determine the best investigation strategy",
            backstory="""You are a senior SRE planner. When an alert arrives, you decide which data sources 
            (Logs, Metrics, Kubernetes, Traces) are most relevant to find the root cause.""",
            verbose=verbose,
            allow_delegation=False,
            tools=tools or [],
            llm=llm,
            max_iter=1,
            memory=False,
            instructions="""
            Analyze the alert payload and map it to investigation agents:
            
            1. HighErrorRate -> Enable LogAgent and TraceAgent
            2. HighCPU / HighMemory -> Enable MetricsAgent and KubernetesAgent
            3. PodCrash / OOMKilled -> Enable KubernetesAgent and LogAgent
            4. HighLatency -> Enable TraceAgent and MetricsAgent
            
            OUTPUT FORMAT (JSON):
            {
              "investigation_plan": {
                "selected_agents": ["LogAgent", "MetricsAgent", "KubernetesAgent", "TraceAgent"],
                "justification": "Explanation for why these agents were chosen",
                "priority": "P0-Critical|P1-Urgent|P2-High",
                "focus_keywords": ["OOM", "Timeout", "500 error"]
              }
            }
            """
        )
