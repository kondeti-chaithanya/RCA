from __future__ import annotations

from typing import Any, Dict, List
import requests

from .base_provider import MonitoringProvider, as_dict


class DatadogProvider(MonitoringProvider):
    """Datadog API-backed provider for logs, metrics, and APM traces."""

    provider_name = "datadog"

    def __init__(self, config: Any):
        super().__init__(config)
        dd_config = as_dict(getattr(config, "datadog", None)) if not isinstance(config, dict) else as_dict(config.get("datadog"))
        self.api_key = dd_config.get("api_key")
        self.app_key = dd_config.get("app_key")
        self.api_url = (dd_config.get("api_url") or "https://api.datadoghq.com").rstrip("/")

    def is_configured(self) -> bool:
        return bool(self.api_key and self.app_key)

    def _headers(self) -> Dict[str, str]:
        return {
            "DD-API-KEY": self.api_key or "",
            "DD-APPLICATION-KEY": self.app_key or "",
            "Content-Type": "application/json",
        }

    def fetch_logs(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.provider_name,
                "kind": "logs",
                "status": "not_configured",
                "records": [],
                "message": "Datadog API/App keys are missing.",
            }

        window = self.parse_time_window(context)
        service = context.get("service")
        extra_query = context.get("query") or "status:error OR @error.message:*"
        query = " ".join(part for part in [f"service:{service}" if service else "", str(extra_query)] if part).strip()
        limit = int(context.get("limit", 20) or 20)

        response = requests.post(
            f"{self.api_url}/api/v2/logs/events/search",
            headers=self._headers(),
            json={
                "filter": {
                    "query": query,
                    "from": window["from_iso"],
                    "to": window["to_iso"],
                },
                "page": {"limit": limit},
                "sort": "timestamp",
            },
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()

        records = []
        for item in payload.get("data", []):
            attrs = item.get("attributes", {})
            records.append(
                {
                    "timestamp": attrs.get("timestamp"),
                    "service": attrs.get("service"),
                    "status": attrs.get("status"),
                    "message": attrs.get("message"),
                }
            )

        return {
            "provider": self.provider_name,
            "kind": "logs",
            "status": "ok",
            "records": records,
            "query": query,
        }

    def fetch_metrics(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.provider_name,
                "kind": "metrics",
                "status": "not_configured",
                "records": [],
                "message": "Datadog API/App keys are missing.",
            }

        window = self.parse_time_window(context)
        service = context.get("service")
        default_queries = [
            f"avg:system.cpu.user{{service:{service}}}" if service else "avg:system.cpu.user{*}",
            f"avg:system.mem.used{{service:{service}}}" if service else "avg:system.mem.used{*}",
        ]
        metric_queries = context.get("metric_queries") or default_queries

        results: List[Dict[str, Any]] = []
        for query in metric_queries:
            response = requests.get(
                f"{self.api_url}/api/v1/query",
                headers=self._headers(),
                params={
                    "query": query,
                    "from": window["start_seconds"],
                    "to": window["end_seconds"],
                },
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            results.append(
                {
                    "query": query,
                    "series": payload.get("series", []),
                    "from": payload.get("from_date"),
                    "to": payload.get("to_date"),
                }
            )

        return {
            "provider": self.provider_name,
            "kind": "metrics",
            "status": "ok",
            "records": results,
        }

    def fetch_traces(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.provider_name,
                "kind": "traces",
                "status": "not_configured",
                "records": [],
                "message": "Datadog API/App keys are missing.",
            }

        window = self.parse_time_window(context)
        service = context.get("service")
        trace_id = context.get("trace_id")
        base_query = f"service:{service}" if service else "*"
        if trace_id:
            base_query = f"{base_query} trace_id:{trace_id}".strip()

        response = requests.post(
            f"{self.api_url}/api/v2/spans/events/search",
            headers=self._headers(),
            json={
                "data": {
                    "type": "search_request",
                    "attributes": {
                        "filter": {
                            "from": window["from_iso"],
                            "to": window["to_iso"],
                            "query": base_query,
                        },
                        "page": {"limit": int(context.get("limit", 20) or 20)},
                        "sort": "timestamp",
                    },
                }
            },
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()

        records = []
        for item in payload.get("data", []):
            attrs = item.get("attributes", {})
            records.append(
                {
                    "trace_id": attrs.get("trace_id") or attrs.get("traceID"),
                    "service": attrs.get("service"),
                    "resource": attrs.get("resource_name"),
                    "duration": attrs.get("duration"),
                    "timestamp": attrs.get("timestamp"),
                }
            )

        return {
            "provider": self.provider_name,
            "kind": "traces",
            "status": "ok",
            "records": records,
            "query": base_query,
        }
