from __future__ import annotations

from collections import deque
from pathlib import Path
from typing import Any, Dict, List
import os

from .base_provider import MonitoringProvider


class DefaultLocalProvider(MonitoringProvider):
    """Fallback provider that preserves the existing local log workflow."""

    provider_name = "local"

    def __init__(self, config: Any):
        super().__init__(config)
        self.log_paths = list(getattr(config, "log_paths", []) or []) if not isinstance(config, dict) else list(config.get("log_paths", []) or [])
        self.code_path = getattr(config, "code_path", None) if not isinstance(config, dict) else config.get("code_path")

    def is_configured(self) -> bool:
        return bool(self.log_paths or self.code_path)

    def fetch_logs(self, context: Dict[str, Any]) -> Dict[str, Any]:
        limit = int(context.get("limit", 20) or 20)
        service = str(context.get("service") or "").lower()
        query = str(context.get("query") or "").lower()
        sample_size = max(limit * 25, 250)
        records: List[Dict[str, Any]] = []

        for log_path in self.log_paths:
            if not os.path.exists(log_path):
                continue

            try:
                with open(log_path, "r", encoding="utf-8", errors="ignore") as handle:
                    recent_lines = list(deque(handle, maxlen=sample_size))
            except OSError:
                continue

            for raw_line in reversed(recent_lines):
                line = raw_line.strip()
                if not line:
                    continue

                haystack = line.lower()
                matched = False
                if service and service in haystack:
                    matched = True
                if query and query in haystack:
                    matched = True
                if any(term in haystack for term in ("error", "exception", "traceback", "failed", "critical")):
                    matched = True

                if not matched:
                    continue

                records.append({
                    "file": log_path,
                    "message": line[:4000],
                })
                if len(records) >= limit:
                    break

            if len(records) >= limit:
                break

        return {
            "provider": self.provider_name,
            "kind": "logs",
            "status": "ok" if records else "fallback",
            "records": records,
            "message": "Local log fallback used." if records else "No matching local log evidence found; existing log-agent tools remain available.",
        }

    def fetch_metrics(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "kind": "metrics",
            "status": "not_available",
            "records": [],
            "message": "Local mode has no live metrics endpoint configured; falling back to existing LLM reasoning.",
        }

    def fetch_traces(self, context: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "kind": "traces",
            "status": "not_available",
            "records": [],
            "message": "Local mode has no live tracing backend configured; falling back to existing reasoning.",
        }
