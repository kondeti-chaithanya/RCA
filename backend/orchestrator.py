import asyncio
import json
import logging
from typing import Dict, Any

from agents.code_agent import CodeAgent
from agents.log_agent import LogAgent
from agents.observability_agents import MetricsAgent, TraceAgent
from providers import create_provider
from tools.github_tool import GitHubCodeFetcher
from utils.notifiers import NotificationManager
from utils.storage import IncidentStorage, UserStorage, IntegrationStorage, WebhookStorage, SecurityStorage, NotificationStorage

logger = logging.getLogger(__name__)


class InvestigationOrchestrator:
    """
    Orchestrates the AI investigation flow:
    Planner -> Specialized Agents -> RCA -> Notification -> Storage
    """
    
    def __init__(self, config):
        self.config = config
        self._crew = None
        self.storage = IncidentStorage(config.database)
        self.users = UserStorage(config.database.url if hasattr(config.database, 'url') else None)
        self.integrations = IntegrationStorage(config.database.url if hasattr(config.database, 'url') else None)
        self.webhooks = WebhookStorage(
            db_url=config.database.url if hasattr(config.database, 'url') else None,
            base_url=config.webhook.base_url
        )
        self.security = SecurityStorage(config.database.url if hasattr(config.database, 'url') else None)
        self.notifications = NotificationStorage(config.database.url if hasattr(config.database, 'url') else None)

    def _apply_integrations_to_config(self):
        """Map connected tool credentials to DebuggerConfig fields."""
        saved = self.integrations.get_integrations()
        
        # Mapping frontend tool IDs to Backend Config fields
        if 'aws' in saved:
            cfg = saved['aws']['config']
            if not self.config.aws.access_key_id:
                self.config.aws.access_key_id = cfg.get('awsAccessKey')
            if not self.config.aws.secret_access_key:
                self.config.aws.secret_access_key = cfg.get('awsSecretKey')
            if self.config.aws.region == 'us-east-1':  # Only overwrite if default or not set
                self.config.aws.region = cfg.get('awsRegion', 'us-east-1')
            if not self.config.aws.webhook_secret:
                self.config.aws.webhook_secret = cfg.get('awsWebhookSecretOptional')
            
        if 'newrelic' in saved:
            cfg = saved['newrelic']['config']
            if not self.config.newrelic.account_id:
                self.config.newrelic.account_id = cfg.get('nrAccountId')
            if not self.config.newrelic.api_key:
                self.config.newrelic.api_key = cfg.get('nrApiKey')
            if not self.config.newrelic.webhook_secret:
                self.config.newrelic.webhook_secret = cfg.get('newrelicWebhookSecretOptional')

        if 'prometheus' in saved:
            self.config.observability.prometheus_url = saved['prometheus']['config'].get('prometheusUrl')

        if 'datadog' in saved:
            cfg = saved['datadog']['config']
            if not self.config.datadog.api_key:
                self.config.datadog.api_key = cfg.get('ddApiKey')
            if not self.config.datadog.app_key:
                self.config.datadog.app_key = cfg.get('ddAppKey')
            if self.config.datadog.api_url == 'https://api.datadoghq.com':
                self.config.datadog.api_url = cfg.get('ddApiUrl', 'https://api.datadoghq.com')

        if 'custom_api' in saved:
            cfg = saved['custom_api']['config']
            self.config.custom_api.tool_name = cfg.get('toolName', 'Custom Tool')
            self.config.custom_api.base_url = cfg.get('baseUrl')
            self.config.custom_api.auth_header = cfg.get('authHeader', 'Authorization')
            self.config.custom_api.api_key = cfg.get('apiKey')
            self.config.custom_api.auth_prefix = cfg.get('authPrefix', 'Bearer')

        if 'github' in saved:
            cfg = saved['github']['config']
            if not self.config.github.token:
                self.config.github.token = cfg.get('githubToken') or cfg.get('token')
            if not self.config.github.default_repo:
                self.config.github.default_repo = cfg.get('repo') or cfg.get('defaultRepo')
            if self.config.github.base_url == 'https://api.github.com':
                self.config.github.base_url = cfg.get('baseUrl', 'https://api.github.com')
            if self.config.github.default_ref == 'main':
                self.config.github.default_ref = cfg.get('defaultRef', 'main')

    def _clone_config(self):
        """Create an isolated config object for a single alert investigation."""
        if hasattr(self.config, 'model_copy'):
            return self.config.model_copy(deep=True)
        import copy
        return copy.deepcopy(self.config)

    def _extract_alert_context(self, alert_data: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize webhook payloads into a provider-friendly context object."""
        labels = alert_data.get('labels', {}) or {}
        annotations = alert_data.get('annotations', {}) or {}

        context = {
            'alert_name': labels.get('alertname') or alert_data.get('alert_name') or alert_data.get('name') or 'Unknown Alert',
            'service': alert_data.get('service') or labels.get('service') or labels.get('app') or labels.get('job') or 'unknown-service',
            'provider': alert_data.get('provider') or labels.get('provider') or annotations.get('provider'),
            'log_group': alert_data.get('log_group') or labels.get('log_group') or annotations.get('log_group'),
            'repo': alert_data.get('repo') or labels.get('repo') or labels.get('repo_url') or annotations.get('repo') or annotations.get('repository'),
            'file': alert_data.get('file') or labels.get('file') or annotations.get('file') or annotations.get('file_path'),
            'timestamp': alert_data.get('timestamp') or alert_data.get('startsAt') or labels.get('timestamp') or annotations.get('timestamp'),
            'trace_id': alert_data.get('trace_id') or labels.get('trace_id') or annotations.get('trace_id'),
            'environment': alert_data.get('environment') or labels.get('environment') or labels.get('env') or annotations.get('environment'),
            'namespace': alert_data.get('namespace') or labels.get('namespace'),
            'query': alert_data.get('query') or annotations.get('description') or labels.get('severity') or '',
            'receiver': alert_data.get('receiver'),
            'branch': alert_data.get('branch') or annotations.get('branch'),
            'ref': alert_data.get('ref') or annotations.get('ref'),
            'commit_sha': alert_data.get('commit_sha') or annotations.get('commit_sha') or labels.get('commit_sha'),
            'limit': alert_data.get('limit', 20),
            'raw_alert': alert_data,
        }

        if alert_data.get('metric_queries'):
            context['metric_queries'] = alert_data.get('metric_queries')
        if alert_data.get('trace_ids'):
            context['trace_ids'] = alert_data.get('trace_ids')
        if alert_data.get('window_minutes'):
            context['window_minutes'] = alert_data.get('window_minutes')

        if not context.get('provider'):
            provider_hint = ' '.join(
                str(item) for item in [
                    context.get('receiver'),
                    alert_data.get('generatorURL'),
                    labels.get('source'),
                    annotations.get('source'),
                ] if item
            ).lower()
            for candidate in ('aws', 'datadog', 'newrelic', 'prometheus'):
                if candidate in provider_hint:
                    context['provider'] = candidate
                    break

        return context

    def _trim_for_prompt(self, value: Any, max_items: int = 8, max_chars: int = 2500):
        """Keep provider evidence compact enough for LLM prompts."""
        if isinstance(value, str):
            return value if len(value) <= max_chars else value[:max_chars] + '... [truncated]'
        if isinstance(value, list):
            return [self._trim_for_prompt(item, max_items=max_items, max_chars=max_chars) for item in value[:max_items]]
        if isinstance(value, dict):
            return {
                key: self._trim_for_prompt(item, max_items=max_items, max_chars=max_chars)
                for key, item in list(value.items())[:25]
            }
        return value

    def _collect_external_evidence(self, config, alert_context: Dict[str, Any], provider) -> Dict[str, Any]:
        """Gather logs, metrics, traces, and GitHub code context with graceful fallback."""
        github_fetcher = GitHubCodeFetcher(config.github.model_dump() if hasattr(config, 'github') else {})
        log_agent = LogAgent(config)
        metrics_agent = MetricsAgent(config)
        trace_agent = TraceAgent(config)
        code_agent = CodeAgent(config)

        evidence = {
            'selected_provider': getattr(provider, 'provider_name', 'local'),
            'logs': log_agent.fetch_logs_with_fallback(provider, alert_context),
            'metrics': metrics_agent.fetch_metrics_with_fallback(provider, alert_context),
            'traces': trace_agent.fetch_traces_with_fallback(provider, alert_context),
            'code': code_agent.fetch_code_with_fallback(github_fetcher, alert_context),
        }

        logger.info(
            "Collected provider evidence using %s | logs=%s metrics=%s traces=%s code=%s",
            evidence['selected_provider'],
            evidence['logs'].get('status'),
            evidence['metrics'].get('status'),
            evidence['traces'].get('status'),
            evidence['code'].get('status'),
        )
        return evidence

    def _build_enriched_question(self, base_question: str, alert_context: Dict[str, Any], external_evidence: Dict[str, Any]) -> str:
        """Append structured provider evidence to the original investigation prompt."""
        compact_context = self._trim_for_prompt(alert_context)
        compact_evidence = self._trim_for_prompt(external_evidence)
        return (
            f"{base_question}\n\n"
            "ALERT CONTEXT (structured webhook payload):\n"
            f"{json.dumps(compact_context, indent=2, default=str)}\n\n"
            "REAL-TIME PROVIDER EVIDENCE (prefer this when available, otherwise continue existing local analysis):\n"
            f"{json.dumps(compact_evidence, indent=2, default=str)}\n"
        )

    @property
    def crew(self):
        """Always apply fresh integrations before returning/creating the crew."""
        self._apply_integrations_to_config()
        try:
            from crew import DebuggerCrew
            return DebuggerCrew(self.config)
        except Exception as e:
            logger.error(f"Failed to initialize DebuggerCrew: {str(e)}")
            raise e
        
    async def investigate(self, alert_data: Dict[str, Any]):
        """
        Main orchestration loop for a single alert.
        """
        alert_context = self._extract_alert_context(alert_data)
        alert_name = alert_context.get('alert_name', 'Unknown Alert')
        service = alert_context.get('service', 'unknown-service')
        description = alert_data.get('annotations', {}).get('description', 'No description provided')
        
        logger.info(f"Starting investigation for: {alert_name} in {service}")
        
        # Special handling for Integration Wizard test alerts
        if alert_name == "ConnectionTest":
            incident_id = self.storage.save_incident(
                alert_name=alert_name,
                service=service,
                payload=alert_data,
                result="Verification Successful: Webhook endpoint is correctly receiving and processing signals."
            )
            logger.info(f"Test alert verified. Incident ID: {incident_id}")
            return incident_id

        # 1. Convert alert data to a structured question for the crew
        historical_rca = self.storage.get_last_rca_by_name(alert_name)
        question = f"Alert: {alert_name}. Service: {service}. Description: {description}. Please investigate the root cause."
        
        if historical_rca:
            logger.info(f"Found historical RCA for {alert_name}. Providing context to agents.")
            question += f"\n\nHISTORICAL CONTEXT (Previous Investigation Results for this same alert name):\n{historical_rca}"
            question += "\n\nPlease check if the current issue matches the historical pattern or if it is a new root cause."

        try:
            self._apply_integrations_to_config()
            runtime_config = self._clone_config()
            provider = create_provider(runtime_config, alert_context.get('provider'))
            external_evidence = self._collect_external_evidence(runtime_config, alert_context, provider)
            runtime_config.runtime_context = {
                'alert_context': alert_context,
                'selected_provider': getattr(provider, 'provider_name', 'local'),
                'external_evidence': external_evidence,
            }
            question = self._build_enriched_question(question, alert_context, external_evidence)

            # 2. Run the Multi-Agent Crew with isolated runtime config
            loop = asyncio.get_event_loop()
            from crew import DebuggerCrew
            crew_instance = DebuggerCrew(runtime_config)
            result_str = await loop.run_in_executor(None, crew_instance.debug, question)
            
            # 3. Store Incident
            incident_id = self.storage.save_incident(
                alert_name=alert_name,
                service=service,
                payload=alert_data,
                result=result_str
            )
            
            # 4. Notify all active channels
            active_channels = self.notifications.get_channels()
            nm = NotificationManager(active_channels)
            nm.broadcast(
                alert_name=alert_name,
                service=service,
                result=result_str,
                incident_id=incident_id
            )
            
            logger.info(f"Investigation complete for {alert_name}. Incident ID: {incident_id}")
            return incident_id
            
        except Exception as e:
            logger.error(f"Failed investigation for {alert_name}: {str(e)}", exc_info=True)
            incident_id = self.storage.save_incident(
                alert_name=alert_name,
                service=service,
                payload=alert_data,
                result=f"Investigation failed: {str(e)}. Please check system logs."
            )
            if self.notifications.get_channels():
                nm = NotificationManager(self.notifications.get_channels())
                nm.broadcast(alert_name, service, f"Investigation failed: {str(e)}", incident_id)
            return incident_id

