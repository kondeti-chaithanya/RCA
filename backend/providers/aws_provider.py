from __future__ import annotations

from typing import Any, Dict, List
import os

from .base_provider import MonitoringProvider, as_dict


class AWSProvider(MonitoringProvider):
    """AWS CloudWatch + X-Ray provider implementation."""

    provider_name = "aws"

    def __init__(self, config: Any):
        super().__init__(config)
        aws_config = as_dict(getattr(config, "aws", None)) if not isinstance(config, dict) else as_dict(config.get("aws"))
        self.region = aws_config.get("region") or os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"
        self.access_key_id = aws_config.get("access_key_id") or os.getenv("AWS_ACCESS_KEY_ID")
        self.secret_access_key = aws_config.get("secret_access_key") or os.getenv("AWS_SECRET_ACCESS_KEY")
        self.session_token = os.getenv("AWS_SESSION_TOKEN")

    def is_configured(self) -> bool:
        return bool(
            (self.access_key_id and self.secret_access_key)
            or os.getenv("AWS_PROFILE")
            or os.getenv("AWS_SESSION_TOKEN")
            or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
            or os.getenv("AWS_ROLE_ARN")
        )

    def _client(self, service_name: str):
        import boto3

        kwargs = {"region_name": self.region}
        if self.access_key_id and self.secret_access_key:
            kwargs["aws_access_key_id"] = self.access_key_id
            kwargs["aws_secret_access_key"] = self.secret_access_key
        if self.session_token:
            kwargs["aws_session_token"] = self.session_token
        return boto3.client(service_name, **kwargs)

    def fetch_logs(self, context: Dict[str, Any]) -> Dict[str, Any]:
        log_group = context.get("log_group") or context.get("logGroup")
        if not log_group and context.get("service"):
            log_group = f"/aws/lambda/{context['service']}"
        if not log_group:
            return {
                "provider": self.provider_name,
                "kind": "logs",
                "status": "skipped",
                "records": [],
                "message": "AWS log fetch skipped because no CloudWatch log group was provided.",
            }

        window = self.parse_time_window(context)
        filter_pattern = context.get("query") or context.get("filter_pattern") or context.get("service") or "ERROR"
        limit = int(context.get("limit", 20) or 20)

        logs_client = self._client("logs")
        response = logs_client.filter_log_events(
            logGroupName=log_group,
            filterPattern=str(filter_pattern),
            startTime=window["start_ms"],
            endTime=window["end_ms"],
            limit=limit,
        )

        records = [
            {
                "timestamp": event.get("timestamp"),
                "message": event.get("message"),
                "log_stream": event.get("logStreamName"),
                "ingestion_time": event.get("ingestionTime"),
            }
            for event in response.get("events", [])
        ]

        return {
            "provider": self.provider_name,
            "kind": "logs",
            "status": "ok",
            "records": records,
            "log_group": log_group,
            "window_minutes": window["minutes"],
        }

    def fetch_metrics(self, context: Dict[str, Any]) -> Dict[str, Any]:
        cloudwatch = self._client("cloudwatch")
        window = self.parse_time_window(context)
        namespace = context.get("namespace") or "AWS/Lambda"
        service_name = context.get("service") or context.get("function_name") or "unknown-service"
        dimension_name = context.get("dimension_name") or ("FunctionName" if namespace.startswith("AWS/") else "ServiceName")
        limit_period = int(context.get("period_seconds", 60) or 60)

        metric_queries = context.get("metric_queries") or [
            {"metric_name": "Errors", "stat": "Sum"},
            {"metric_name": "Duration", "stat": "Average"},
            {"metric_name": "Invocations", "stat": "Sum"},
        ]

        queries: List[Dict[str, Any]] = []
        for index, item in enumerate(metric_queries, start=1):
            if isinstance(item, str):
                metric_name = item
                stat = "Average"
            else:
                metric_name = item.get("metric_name") or item.get("name") or f"metric_{index}"
                stat = item.get("stat") or item.get("statistics") or "Average"

            queries.append(
                {
                    "Id": f"q{index}",
                    "MetricStat": {
                        "Metric": {
                            "Namespace": namespace,
                            "MetricName": metric_name,
                            "Dimensions": [{"Name": dimension_name, "Value": str(service_name)}],
                        },
                        "Period": limit_period,
                        "Stat": stat,
                    },
                    "ReturnData": True,
                }
            )

        response = cloudwatch.get_metric_data(
            MetricDataQueries=queries,
            StartTime=window["start"],
            EndTime=window["end"],
            ScanBy="TimestampAscending",
        )

        results = [
            {
                "id": metric.get("Id"),
                "label": metric.get("Label"),
                "timestamps": metric.get("Timestamps", []),
                "values": metric.get("Values", []),
                "status_code": metric.get("StatusCode"),
            }
            for metric in response.get("MetricDataResults", [])
        ]

        return {
            "provider": self.provider_name,
            "kind": "metrics",
            "status": "ok",
            "records": results,
            "namespace": namespace,
        }

    def fetch_traces(self, context: Dict[str, Any]) -> Dict[str, Any]:
        trace_ids = context.get("trace_ids") or context.get("trace_id") or []
        if isinstance(trace_ids, str):
            trace_ids = [trace_ids]

        trace_ids = [trace_id for trace_id in trace_ids if trace_id]
        if not trace_ids:
            return {
                "provider": self.provider_name,
                "kind": "traces",
                "status": "skipped",
                "records": [],
                "message": "AWS X-Ray fetch skipped because the alert did not include a trace ID.",
            }

        xray = self._client("xray")
        response = xray.batch_get_traces(TraceIds=trace_ids[:5])
        records = []
        for trace in response.get("Traces", []):
            records.append(
                {
                    "id": trace.get("Id"),
                    "duration": trace.get("Duration"),
                    "limit_exceeded": trace.get("LimitExceeded"),
                    "segments": trace.get("Segments", []),
                }
            )

        return {
            "provider": self.provider_name,
            "kind": "traces",
            "status": "ok",
            "records": records,
        }
