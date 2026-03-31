from __future__ import annotations

from typing import Any, Dict
import requests

from .base_provider import MonitoringProvider, as_dict


class NewRelicProvider(MonitoringProvider):
    """New Relic provider using NerdGraph/NRQL."""

    provider_name = "newrelic"

    def __init__(self, config: Any):
        super().__init__(config)
        nr_config = as_dict(getattr(config, "newrelic", None)) if not isinstance(config, dict) else as_dict(config.get("newrelic"))
        self.account_id = nr_config.get("account_id")
        self.api_key = nr_config.get("api_key")
        self.graphql_url = "https://api.newrelic.com/graphql"

    def is_configured(self) -> bool:
        return bool(self.account_id and self.api_key)

    def _run_nrql(self, query: str):
        response = requests.post(
            self.graphql_url,
            headers={
                "Api-Key": self.api_key or "",
                "Content-Type": "application/json",
            },
            json={
                "query": """
                    query($accountId: Int!, $nrql: Nrql!) {
                      actor {
                        account(id: $accountId) {
                          nrql(query: $nrql) {
                            results
                          }
                        }
                      }
                    }
                """,
                "variables": {
                    "accountId": int(self.account_id),
                    "nrql": query,
                },
            },
            timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
        return payload.get("data", {}).get("actor", {}).get("account", {}).get("nrql", {}).get("results", [])

    def fetch_logs(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.provider_name,
                "kind": "logs",
                "status": "not_configured",
                "records": [],
                "message": "New Relic account ID or API key is missing.",
            }

        minutes = self.parse_time_window(context)["minutes"]
        limit = int(context.get("limit", 20) or 20)
        service = context.get("service")
        where = []
        if service:
            where.append(f"service.name = '{service}' OR entity.name = '{service}'")
        if context.get("trace_id"):
            where.append(f"trace.id = '{context['trace_id']}'")
        where_clause = f" WHERE {' AND '.join(f'({item})' for item in where)}" if where else ""

        nrql = (
            "SELECT timestamp, message, level, service.name, entity.name "
            f"FROM Log{where_clause} SINCE {minutes} minutes ago LIMIT {limit}"
        )
        records = self._run_nrql(nrql)
        return {
            "provider": self.provider_name,
            "kind": "logs",
            "status": "ok",
            "records": records,
            "query": nrql,
        }

    def fetch_metrics(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.provider_name,
                "kind": "metrics",
                "status": "not_configured",
                "records": [],
                "message": "New Relic account ID or API key is missing.",
            }

        minutes = self.parse_time_window(context)["minutes"]
        service = context.get("service")
        where_clause = (
            f" WHERE appName = '{service}' OR entity.name = '{service}' OR service.name = '{service}'"
            if service
            else ""
        )
        nrql = (
            "SELECT average(cpuPercent), average(memoryUsedBytes), rate(count(apm.service.error.count), 1 minute) "
            f"FROM Metric{where_clause} SINCE {minutes} minutes ago TIMESERIES"
        )
        records = self._run_nrql(nrql)
        return {
            "provider": self.provider_name,
            "kind": "metrics",
            "status": "ok",
            "records": records,
            "query": nrql,
        }

    def fetch_traces(self, context: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.provider_name,
                "kind": "traces",
                "status": "not_configured",
                "records": [],
                "message": "New Relic account ID or API key is missing.",
            }

        minutes = self.parse_time_window(context)["minutes"]
        trace_id = context.get("trace_id")
        service = context.get("service")
        where = []
        if trace_id:
            where.append(f"trace.id = '{trace_id}'")
        if service:
            where.append(f"service.name = '{service}' OR entity.name = '{service}'")
        where_clause = f" WHERE {' AND '.join(f'({item})' for item in where)}" if where else ""
        nrql = (
            "SELECT timestamp, trace.id, name, duration.ms, category, error.message "
            f"FROM Span{where_clause} SINCE {minutes} minutes ago LIMIT 20"
        )
        records = self._run_nrql(nrql)
        return {
            "provider": self.provider_name,
            "kind": "traces",
            "status": "ok",
            "records": records,
            "query": nrql,
        }
