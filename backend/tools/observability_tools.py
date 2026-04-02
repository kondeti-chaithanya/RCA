from typing import List, Dict, Any
from crewai.tools import tool
import os
import logging

logger = logging.getLogger(__name__)

def create_prometheus_tools(config: Dict[str, Any]):
    prometheus_url = config.get('prometheus_url')
    if not prometheus_url:
        return []
    
    @tool("query_prometheus")
    def query_prometheus(query: str, time_range_minutes: int = 30) -> str:
        """
        Query Prometheus using PromQL.
        Args:
            query: The PromQL query string.
            time_range_minutes: How many minutes of data to look back (default 30).
        """
        try:
            from prometheus_api_client import PrometheusConnect
            prom = PrometheusConnect(url=prometheus_url, disable_ssl=True)
            # This is a simplified wrapper for the agent
            result = prom.custom_query(query=query)
            return str(result)
        except Exception as e:
            return f"Error querying Prometheus: {str(e)}"

    return [query_prometheus]

def create_kubernetes_tools(config: Dict[str, Any]):
    kubeconfig = config.get('kubeconfig')
    # Only enable Kubernetes tools when explicitly configured or running in-cluster.
    if not kubeconfig and not os.getenv("KUBERNETES_SERVICE_HOST"):
        return []
    
    @tool("get_pod_status")
    def get_pod_status(namespace: str, label_selector: str = "") -> str:
        """
        Get the status of pods in a specific Kubernetes namespace.
        """
        try:
            from kubernetes import client, config as k8s_config
            if kubeconfig and os.path.exists(kubeconfig):
                k8s_config.load_kube_config(config_file=kubeconfig)
            else:
                try:
                    k8s_config.load_incluster_config()
                except:
                    k8s_config.load_kube_config() # Fallback to default
            
            v1 = client.CoreV1Api()
            pods = v1.list_namespaced_pod(namespace, label_selector=label_selector)
            
            results = []
            for pod in pods.items:
                results.append({
                    "name": pod.metadata.name,
                    "status": pod.status.phase,
                    "restarts": sum(c.restart_count for c in pod.status.container_statuses) if pod.status.container_statuses else 0,
                    "last_event": pod.status.reason
                })
            return str(results)
        except Exception as e:
            return f"Error getting Kubernetes pod status: {str(e)}"

    @tool("get_cluster_events")
    def get_cluster_events(namespace: str) -> str:
        """
        Get recent events from a Kubernetes namespace.
        """
        try:
            from kubernetes import client, config as k8s_config
            v1 = client.CoreV1Api()
            events = v1.list_namespaced_event(namespace)
            
            results = []
            for event in events.items:
                results.append({
                    "type": event.type,
                    "reason": event.reason,
                    "message": event.message,
                    "object": event.involved_object.name
                })
            return str(results[-10:]) # Return last 10 events
        except Exception as e:
            return f"Error getting Kubernetes events: {str(e)}"

    return [get_pod_status, get_cluster_events]

def create_trace_tools(config: Dict[str, Any]):
    jaeger_url = config.get('jaeger_url', 'http://localhost:16686')
    
    @tool("get_trace_details")
    def get_trace_details(service_name: str, operation: str = "", limit: int = 5) -> str:
        """
        Query Jaeger for trace details of a specific service and operation.
        """
        import requests
        try:
            # Querying Jaeger query API
            api_url = f"{jaeger_url.rstrip('/')}/api/traces"
            params = {
                "service": service_name,
                "limit": limit
            }
            if operation:
                params["operation"] = operation
                
            response = requests.get(api_url, params=params)
            response.raise_for_status()
            traces = response.json()
            
            summary = []
            for trace in traces.get('data', []):
                trace_id = trace.get('traceID')
                # Simplistic summary of spans
                spans = trace.get('spans', [])
                errors = [s for s in spans if any(tag.get('key') == 'error' and tag.get('value') is True for tag in s.get('tags', []))]
                summary.append({
                    "trace_id": trace_id,
                    "span_count": len(spans),
                    "error_count": len(errors)
                })
            return str(summary)
        except Exception as e:
            return f"Error querying Jaeger: {str(e)}"

    return [get_trace_details]
