from __future__ import annotations

from typing import Any, Dict, List
import requests

from .base_provider import MonitoringProvider, as_dict


class PrometheusProvider(MonitoringProvider):
    """Prometheus HTTP API provider for live metrics collection."""

    provider_name = "prometheus"

    def __init__(self, config: Any):
        super().__init__(config)
        obs_config = as_dict(getattr(config, "observability", None)) if not isinstance(config, dict) else as_dict(config.get("observability"))
        self.prometheus_url = (obs_config.get("prometheus_url") or "").rstrip("/")

    def is_configured(self) -> bool:
        return bool(self.prometheus_url)

    def fetch_logs(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "kind": "logs",
            "status": "unsupported",
            "records": [],
            "message": "Prometheus exposes metrics only. Falling back to local or provider-specific log tooling.",
        }

    def fetch_metrics(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.provider_name,
                "kind": "metrics",
                "status": "not_configured",
                "records": [],
                "message": "Prometheus URL is not configured.",
            }

        window = self.parse_time_window(context)
        service = context.get("service") or context.get("job") or ""
        http_selector = f'{{job="{service}"}}' if service else ""
        http_error_selector = f'{{job="{service}",status=~"5.."}}' if service else '{status=~"5.."}'
        metric_queries = context.get("metric_queries") or [
            f"sum(rate(http_requests_total{http_selector}[5m]))",
            f"sum(rate(http_requests_total{http_error_selector}[5m]))",
            f"avg(rate(process_cpu_seconds_total{http_selector}[5m]))" if service else "avg(rate(process_cpu_seconds_total[5m]))",
            f"avg(process_resident_memory_bytes{http_selector})" if service else "avg(process_resident_memory_bytes)",
        ]

        results: List[Dict[str, Any]] = []
        for query in metric_queries:
            response = requests.get(
                f"{self.prometheus_url}/api/v1/query_range",
                params={
                    "query": query,
                    "start": window["start_seconds"],
                    "end": window["end_seconds"],
                    "step": context.get("step", "60s"),
                },
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            results.append(
                {
                    "query": query,
                    "status": payload.get("status"),
                    "result_type": payload.get("data", {}).get("resultType"),
                    "result": payload.get("data", {}).get("result", []),
                }
            )

        return {
            "provider": self.provider_name,
            "kind": "metrics",
            "status": "ok",
            "records": results,
        }

    def fetch_traces(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "kind": "traces",
            "status": "unsupported",
            "records": [],
            "message": "Prometheus does not provide distributed traces natively. Falling back to existing trace tooling.",
        }
