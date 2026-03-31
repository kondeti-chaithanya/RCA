from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional
import logging

logger = logging.getLogger(__name__)


def as_dict(value: Any) -> Dict[str, Any]:
    """Convert a Pydantic model or mapping-like object to a plain dict."""
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        try:
            return value.model_dump()
        except Exception:
            return {}
    if isinstance(value, dict):
        return value
    return {}


class MonitoringProvider(ABC):
    """Base abstraction for external monitoring providers."""

    provider_name = "base"

    def __init__(self, config: Any):
        self.config = config

    def is_configured(self) -> bool:
        """Return whether the provider is likely usable in the current environment."""
        return True

    @abstractmethod
    def fetch_logs(self, context: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def fetch_metrics(self, context: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def fetch_traces(self, context: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def collect_alert_evidence(self, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Safely collect logs, metrics, and traces for an alert context."""
        ctx = context or {}
        return {
            "provider": self.provider_name,
            "logs": self._safe_fetch("logs", self.fetch_logs, ctx),
            "metrics": self._safe_fetch("metrics", self.fetch_metrics, ctx),
            "traces": self._safe_fetch("traces", self.fetch_traces, ctx),
        }

    def _safe_fetch(
        self,
        kind: str,
        fetcher: Callable[[Dict[str, Any]], Dict[str, Any]],
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        try:
            result = fetcher(context) or {}
            result.setdefault("provider", self.provider_name)
            result.setdefault("kind", kind)
            result.setdefault("status", "ok")
            result.setdefault("records", [])
            return result
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            logger.warning("%s provider %s fetch failed: %s", self.provider_name, kind, exc, exc_info=True)
            return {
                "provider": self.provider_name,
                "kind": kind,
                "status": "error",
                "records": [],
                "error": str(exc),
            }

    @staticmethod
    def parse_time_window(context: Optional[Dict[str, Any]] = None, default_minutes: int = 10) -> Dict[str, Any]:
        """Build a normalized time window from alert context."""
        ctx = context or {}
        end_time = datetime.now(timezone.utc)

        timestamp = ctx.get("timestamp") or ctx.get("alert_timestamp") or ctx.get("startsAt")
        if isinstance(timestamp, str) and timestamp.strip():
            try:
                cleaned = timestamp.replace("Z", "+00:00")
                parsed = datetime.fromisoformat(cleaned)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                end_time = parsed.astimezone(timezone.utc)
            except ValueError:
                logger.debug("Could not parse timestamp %s for provider window", timestamp)

        try:
            minutes = int(ctx.get("window_minutes") or ctx.get("lookback_minutes") or default_minutes)
        except (TypeError, ValueError):
            minutes = default_minutes

        start_time = end_time - timedelta(minutes=max(minutes, 1))
        return {
            "start": start_time,
            "end": end_time,
            "start_ms": int(start_time.timestamp() * 1000),
            "end_ms": int(end_time.timestamp() * 1000),
            "start_seconds": int(start_time.timestamp()),
            "end_seconds": int(end_time.timestamp()),
            "from_iso": start_time.isoformat(),
            "to_iso": end_time.isoformat(),
            "minutes": minutes,
        }

    @staticmethod
    def build_service_query(context: Optional[Dict[str, Any]] = None, default: str = "") -> str:
        """Return a provider-neutral query string from alert context."""
        ctx = context or {}
        parts = [
            str(ctx.get("service") or "").strip(),
            str(ctx.get("query") or ctx.get("error") or ctx.get("alert_name") or "").strip(),
            str(ctx.get("environment") or "").strip(),
        ]
        query = " ".join(part for part in parts if part)
        return query or default

    @staticmethod
    def has_records(result: Optional[Dict[str, Any]]) -> bool:
        records = (result or {}).get("records")
        return isinstance(records, list) and len(records) > 0
