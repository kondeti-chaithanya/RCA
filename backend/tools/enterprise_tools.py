from typing import List, Dict, Any
from crewai.tools import tool
import os
import logging

logger = logging.getLogger(__name__)

def create_cloudwatch_tools(config: Dict[str, Any]):
    """
    Creates tools for AWS CloudWatch Metrics and Logs analysis.
    Requires: boto3
    """
    region = config.get('region', 'us-east-1')
    access_key = config.get('access_key_id')
    secret_key = config.get('secret_access_key')
    
    @tool("query_cloudwatch_metrics")
    def query_cw_metrics(metric_name: str, namespace: str, dimensions: List[str] = None) -> str:
        """
        Query AWS CloudWatch for specific metrics.
        Args:
            metric_name: CloudWatch metric name.
            namespace: CloudWatch namespace, such as AWS/Lambda.
            dimensions: Optional list of dimension filters in "Name=Value" format.
        """
        try:
            import boto3
            from datetime import datetime, timedelta
            
            if access_key and secret_key:
                cw = boto3.client('cloudwatch', region_name=region, aws_access_key_id=access_key, aws_secret_access_key=secret_key)
            else:
                cw = boto3.client('cloudwatch', region_name=region)
            
            # Simplified query for the last 1 hour
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(hours=1)
            
            # Map dimensions if provided
            cw_dims = []
            if dimensions:
                for dim in dimensions:
                    if not isinstance(dim, str) or "=" not in dim:
                        return (
                            "Invalid CloudWatch dimensions format. "
                            "Use a list like ['FunctionName=my-func', 'Resource=my-func']."
                        )
                    name, value = dim.split("=", 1)
                    cw_dims.append({'Name': name.strip(), 'Value': value.strip()})
                    
            response = cw.get_metric_statistics(
                Namespace=namespace,
                MetricName=metric_name,
                Dimensions=cw_dims,
                StartTime=start_time,
                EndTime=end_time,
                Period=60,
                Statistics=['Average', 'Sum']
            )
            
            return str(response.get('Datapoints', []))
        except Exception as e:
            return f"Error querying CloudWatch Metrics: {str(e)}"

    @tool("search_cloudwatch_logs")
    def search_cw_logs(log_group: str, filter_pattern: str, limit: int = 10) -> str:
        """
        Search AWS CloudWatch Logs for a specific pattern.
        """
        try:
            import boto3
            from datetime import datetime, timedelta
            
            if access_key and secret_key:
                logs = boto3.client('logs', region_name=region, aws_access_key_id=access_key, aws_secret_access_key=secret_key)
            else:
                logs = boto3.client('logs', region_name=region)
            
            end_time = int(datetime.utcnow().timestamp() * 1000)
            start_time = end_time - (3600 * 1000) # Last 1 hour
            
            response = logs.filter_log_events(
                logGroupName=log_group,
                filterPattern=filter_pattern,
                startTime=start_time,
                endTime=end_time,
                limit=limit
            )
            
            events = response.get('events', [])
            return str([e.get('message') for e in events])
        except Exception as e:
            return f"Error searching CloudWatch Logs: {str(e)}"

    return [query_cw_metrics, search_cw_logs]

def create_newrelic_tools(config: Dict[str, Any]):
    """
    Creates tools for New Relic Telemetry analysis via GraphQL API.
    """
    account_id = config.get('account_id')
    api_key = config.get('api_key')

    if not account_id or not api_key:
        return []
    
    @tool("query_newrelic_nrql")
    def query_nrql(query: str) -> str:
        """
        Run a NRQL query against the New Relic account.
        Example: 'SELECT count(*) FROM Transaction WHERE appName = "MyApp" FACET httpResponseCode'
        """
        import requests
        if not account_id or not api_key:
            return "New Relic Account ID or API Key missing in configuration."
            
        try:
            gql_url = "https://api.newrelic.com/graphql"
            headers = {
                "Api-Key": api_key,
                "Content-Type": "application/json"
            }
            
            nrql_gql = f"""
            {{
              actor {{
                account(id: {account_id}) {{
                  nrql(query: "{query}") {{
                    results
                  }}
                }}
              }}
            }}
            """
            
            response = requests.post(gql_url, json={'query': nrql_gql}, headers=headers)
            response.raise_for_status()
            return str(response.json())
        except Exception as e:
            return f"Error querying New Relic: {str(e)}"

    @tool("search_newrelic_logs")
    def search_nr_logs(service_name: str, query: str = "", limit: int = 20) -> str:
        """
        Search New Relic Logs for a specific service.
        Args:
            service_name: Name of the service to search logs for.
            query: Optional additional NRQL filter (e.g., 'AND level = "ERROR"').
            limit: Max number of log events to return.
        """
        import requests
        if not account_id or not api_key:
            return "New Relic configuration missing."

        try:
            gql_url = "https://api.newrelic.com/graphql"
            headers = {"Api-Key": api_key, "Content-Type": "application/json"}
            
            nrql = f"SELECT message, timestamp, level FROM Log WHERE (service.name = '{service_name}' OR entity.name = '{service_name}') {query} SINCE 1 hour ago LIMIT {limit}"
            
            nrql_gql = f"""
            {{
              actor {{
                account(id: {account_id}) {{
                  nrql(query: "{nrql}") {{
                    results
                  }}
                }}
              }}
            }}
            """
            
            response = requests.post(gql_url, json={'query': nrql_gql}, headers=headers)
            response.raise_for_status()
            results = response.json().get('data', {}).get('actor', {}).get('account', {}).get('nrql', {}).get('results', [])
            return str(results)
        except Exception as e:
            return f"Error searching New Relic logs: {str(e)}"

    return [query_nrql, search_nr_logs]

def create_datadog_tools(config: Dict[str, Any]):
    """
    Creates tools for Datadog Metrics and Logs analysis.
    """
    api_key = config.get('api_key')
    app_key = config.get('app_key')
    api_url = config.get('api_url', 'https://api.datadoghq.com')

    if not api_key or not app_key:
        return []

    @tool("query_datadog_metrics")
    def query_dd_metrics(query: str, from_time: int = None, to_time: int = None) -> str:
        """
        Query Datadog for specific metrics using the Query API.
        Example query: 'avg:system.cpu.idle{host:host0}'
        """
        import requests
        import time
        if not api_key or not app_key:
            return "Datadog API Key or App Key missing."

        try:
            url = f"{api_url}/api/v1/query"
            headers = {
                "DD-API-KEY": api_key,
                "DD-APPLICATION-KEY": app_key,
                "Content-Type": "application/json"
            }
            
            now = int(time.time())
            params = {
                "query": query,
                "from": from_time or (now - 3600),
                "to": to_time or now
            }
            
            response = requests.get(url, params=params, headers=headers)
            response.raise_for_status()
            return str(response.json())
        except Exception as e:
            return f"Error querying Datadog: {str(e)}"

    @tool("search_datadog_logs")
    def search_dd_logs(query: str, limit: int = 15) -> str:
        """
        Search Datadog Logs using the V2 Logs API.
        Example query: 'service:auth-service status:error'
        """
        import requests
        import time
        if not api_key or not app_key:
            return "Datadog configuration missing."

        try:
            url = f"{api_url}/api/v2/logs/events/search"
            headers = {
                "DD-API-KEY": api_key,
                "DD-APPLICATION-KEY": app_key,
                "Content-Type": "application/json"
            }
            
            now = int(time.time())
            body = {
                "filter": {
                    "query": query,
                    "from": (now - 3600) * 1000,
                    "to": now * 1000
                },
                "page": {"limit": limit},
                "sort": "timestamp"
            }
            
            response = requests.post(url, json=body, headers=headers)
            response.raise_for_status()
            results = response.json().get('data', [])
            return str([r.get('attributes', {}).get('message') for r in results])
        except Exception as e:
            return f"Error searching Datadog logs: {str(e)}"

    return [query_dd_metrics, search_dd_logs]

def create_custom_api_tools(config: Dict[str, Any]):
    """
    Creates a generic tool for querying any custom API.
    """
    tool_name = config.get('tool_name', 'Custom Tool')
    base_url = config.get('base_url')
    auth_header = config.get('auth_header', 'Authorization')
    api_key = config.get('api_key')
    auth_prefix = config.get('auth_prefix', 'Bearer')

    if not base_url or not api_key:
        return []

    @tool(f"query_{tool_name.lower().replace(' ', '_')}")
    def query_custom_api(endpoint: str, method: str = "GET", params: str = "", body: str = "") -> str:
        """
        Query a custom API for evidence.
        Args:
            endpoint: API path to call (e.g. /v1/traces)
            method: HTTP method (GET or POST)
            params: Optional JSON string of query parameters (e.g. {"service":"api"})
            body: Optional JSON string of request body (POST only)
        """
        import requests
        import json

        params_obj = None
        body_obj = None
        if params:
            if isinstance(params, dict):
                params_obj = params
            else:
                try:
                    params_obj = json.loads(params)
                except json.JSONDecodeError as exc:
                    return f"Invalid params JSON: {exc}"
        if body:
            if isinstance(body, dict):
                body_obj = body
            else:
                try:
                    body_obj = json.loads(body)
                except json.JSONDecodeError as exc:
                    return f"Invalid body JSON: {exc}"

        try:
            url = f"{base_url.rstrip('/')}/{endpoint.lstrip('/')}"
            headers = {
                auth_header: f"{auth_prefix} {api_key}".strip(),
                "Content-Type": "application/json"
            }
            
            if method.upper() == "GET":
                response = requests.get(url, params=params_obj, headers=headers)
            else:
                response = requests.post(url, json=body_obj, headers=headers)
                
            response.raise_for_status()
            return str(response.json())
        except Exception as e:
            return f"Error querying {tool_name}: {str(e)}"

    return [query_custom_api]

def create_unified_log_tool(config: Dict[str, Any]):
    """
    Creates a single, dynamic tool that fetches logs from whichever provider is configured.
    This makes the agent provider-agnostic.
    """
    # Initialize all potential sub-tools with their respective configs
    aws_config = config.get('aws', {})
    nr_config = config.get('newrelic', {})
    dd_config = config.get('datadog', {})
    
    # Extract providers
    has_aws = bool(aws_config.get('region'))
    has_nr = bool(nr_config.get('api_key') and nr_config.get('account_id'))
    has_dd = bool(dd_config.get('api_key'))

    def _normalize_prefix(prefix: str) -> str:
        prefix = str(prefix).strip()
        if not prefix:
            return ""
        if not prefix.startswith("/"):
            prefix = "/" + prefix
        return prefix.rstrip("/")

    @tool("fetch_logs")
    def fetch_logs(service_name: str, query: str = "", limit: int = 20, account_id: str = "") -> str:
        """
        Dynamically fetch logs for a service from the active monitoring provider (AWS, New Relic, or Datadog).
        Args:
            service_name: The name of the service/entity to look up.
            query: Optional keywords or filters to refine the search.
            limit: Maximum number of log lines to return.
            account_id: Optional AWS account ID (used for cross-account log access).
        """
        effective_aws = aws_config
        acct_map = aws_config.get("account_credentials") or {}
        if account_id and isinstance(acct_map, dict) and account_id in acct_map:
            acct_cfg = acct_map.get(account_id) or {}
            # Merge with defaults so we keep log group/prefix fallbacks if not provided.
            effective_aws = {**aws_config, **acct_cfg}

        def _candidate_log_groups(name: str) -> List[str]:
            if not name:
                return []
            explicit = effective_aws.get("log_group")
            if explicit:
                return [explicit]
            prefix = effective_aws.get("log_group_prefix")
            if prefix:
                normalized = _normalize_prefix(prefix)
                return [f"{normalized}/{name}"]
            if name.startswith("/"):
                return [name]
            return [f"/ecs/{name}", f"/aws/ecs/{name}", f"/aws/lambda/{name}"]

        has_aws_effective = bool(effective_aws.get("region"))

        # 1. Try New Relic first (often highest fidelity for logs)
        if has_nr:
            try:
                # Re-use the logic from search_nr_logs internally
                from .enterprise_tools import create_newrelic_tools
                nr_tools = create_newrelic_tools(nr_config)
                # Call search_newrelic_logs (second tool in list)
                return nr_tools[1]._run(service_name=service_name, query=query, limit=limit)
            except Exception as e:
                logger.warning(f"New Relic log fetch failed, falling back: {e}")

        # 2. Try Datadog
        if has_dd:
            try:
                from .enterprise_tools import create_datadog_tools
                dd_tools = create_datadog_tools(dd_config)
                # Call search_datadog_logs (second tool in list)
                return dd_tools[1]._run(query=f"service:{service_name} {query}", limit=limit)
            except Exception as e:
                logger.warning(f"Datadog log fetch failed, falling back: {e}")

        # 3. Try AWS CloudWatch
        if has_aws_effective:
            try:
                from .enterprise_tools import create_cloudwatch_tools
                cw_tools = create_cloudwatch_tools(effective_aws)
                log_groups = _candidate_log_groups(service_name)
                last_error = None
                for log_group in log_groups:
                    result = cw_tools[1]._run(log_group=log_group, filter_pattern=query, limit=limit)
                    if isinstance(result, str):
                        lower = result.lower()
                        if "error searching cloudwatch logs" in lower and (
                            "resourcenotfoundexception" in lower or "does not exist" in lower
                        ):
                            last_error = result
                            continue
                    return result
                if log_groups:
                    detail = f" Last error: {last_error}" if last_error else ""
                    return (
                        "CloudWatch fallback failed: log group not found for service "
                        f"'{service_name}'. Tried: {', '.join(log_groups)}.{detail}"
                    )
                return "CloudWatch fallback failed: no log group candidates were available."
            except Exception as e:
                return f"CloudWatch fallback failed: {e}. Also tried NR/DD but they were not configured or failed."

        return "No external monitoring provider (AWS, NR, DD) is fully configured for log fetching."

    return [fetch_logs]

def create_unified_trace_tool(config: Dict[str, Any]):
    """
    Creates a single, dynamic tool that fetches traces from whichever provider is configured.
    Truly dynamic: only uses providers that have active configuration.
    """
    aws_config = config.get('aws', {})
    nr_config = config.get('newrelic', {})
    dd_config = config.get('datadog', {})
    obs_config = config.get('observability', {})
    custom_api = config.get('custom_api', {})
    
    # Identify active providers
    has_aws = bool(aws_config.get('region'))
    has_nr = bool(nr_config.get('api_key') and nr_config.get('account_id'))
    has_dd = bool(dd_config.get('api_key'))
    jaeger_url = obs_config.get('jaeger_url') # Only use if explicitly provided
    has_custom = bool(
        custom_api.get('base_url')
        and custom_api.get('api_key')
        and "trace" in custom_api.get('tool_name', '').lower()
    )

    @tool("fetch_trace_details")
    def fetch_trace_details(service_name: str, operation: str = "", limit: int = 5) -> str:
        """
        Dynamically fetch distributed traces for a service from the active provider.
        The system will automatically detect and query the configured backend (New Relic, Datadog, Jaeger, etc.)
        """
        # 1. Try New Relic (Priority 1)
        if has_nr:
            try:
                from .enterprise_tools import create_newrelic_tools
                nr_tools = create_newrelic_tools(nr_config)
                query = f"SELECT * FROM Span WHERE (service.name = '{service_name}' OR entity.name = '{service_name}')"
                if operation: query += f" AND name = '{operation}'"
                query += f" SINCE 1 hour ago LIMIT {limit}"
                return nr_tools[0]._run(query=query)
            except Exception as e:
                logger.warning(f"New Relic trace fetch failed: {e}")

        # 2. Try Datadog (Priority 2)
        if has_dd:
            try:
                from .enterprise_tools import create_datadog_tools
                dd_tools = create_datadog_tools(dd_config)
                # Querying logs with trace context as a proxy for raw span fetch in V2 API
                return dd_tools[1]._run(query=f"service:{service_name} status:error", limit=limit)
            except Exception as e:
                logger.warning(f"Datadog trace fetch failed: {e}")

        # 3. Try Custom Tracing API (Priority 3)
        if has_custom:
            try:
                from .enterprise_tools import create_custom_api_tools
                custom_tools = create_custom_api_tools(custom_api)
                if not custom_tools:
                    return "Custom tracing API is not fully configured."
                return custom_tools[0]._run(endpoint=f"/traces?service={service_name}", method="GET")
            except Exception as e:
                logger.warning(f"Custom tracing API fetch failed: {e}")

        # 4. Try AWS X-Ray when AWS is configured.
        if has_aws:
            try:
                import boto3
                from datetime import datetime, timedelta, timezone

                access_key = aws_config.get('access_key_id')
                secret_key = aws_config.get('secret_access_key')
                region = aws_config.get('region', 'us-east-1')

                if access_key and secret_key:
                    xray = boto3.client(
                        'xray',
                        region_name=region,
                        aws_access_key_id=access_key,
                        aws_secret_access_key=secret_key
                    )
                else:
                    xray = boto3.client('xray', region_name=region)

                end_time = datetime.now(timezone.utc)
                start_time = end_time - timedelta(hours=1)
                response = xray.get_trace_summaries(
                    StartTime=start_time,
                    EndTime=end_time,
                    FilterExpression=f'service("{service_name}")',
                    Sampling=False
                )

                summaries = response.get('TraceSummaries', [])[:limit]
                return str([
                    {
                        "trace_id": summary.get("Id"),
                        "duration": summary.get("Duration"),
                        "response_time": summary.get("ResponseTime"),
                        "has_error": summary.get("HasError"),
                        "has_fault": summary.get("HasFault"),
                        "has_throttle": summary.get("HasThrottle"),
                    }
                    for summary in summaries
                ])
            except Exception as e:
                logger.warning(f"AWS X-Ray trace fetch failed: {e}")

        # 5. Fallback to Jaeger (Only if explicitly configured)
        if jaeger_url:
            try:
                import requests
                api_url = f"{jaeger_url.rstrip('/')}/api/traces"
                params = {"service": service_name, "limit": limit}
                if operation: params["operation"] = operation
                response = requests.get(api_url, params=params, timeout=5)
                response.raise_for_status()
                return str(response.json())
            except Exception as e:
                return f"Jaeger fetch failed: {e}. No other trace providers are configured."

        return "No distributed tracing provider (New Relic, Datadog, AWS X-Ray, Jaeger, or Custom Tracing API) is configured."

    return [fetch_trace_details]
