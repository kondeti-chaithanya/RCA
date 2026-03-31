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

    def _apply_integrations_to_config(self, owner_email: str):
        """Map connected tool credentials to DebuggerConfig fields for a specific owner."""
        saved = self.integrations.get_integrations(owner_email)
        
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

    def get_crew(self, owner_email: str):
        """Always apply fresh integrations for the owner before returning/creating the crew."""
        self._apply_integrations_to_config(owner_email)
        # Re-initialize crew to pick up latest config changes from UI/Env
        try:
            from crew import DebuggerCrew
            return DebuggerCrew(self.config)
        except Exception as e:
            logger.error(f"Failed to initialize DebuggerCrew: {str(e)}")
            raise e
        
    async def investigate(self, alert_data: Dict[str, Any], owner_email: str = "system"):
        """
        Main orchestration loop for a single alert, scoped to an owner.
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
                result="Verification Successful: Webhook endpoint is correctly receiving and processing signals.",
                owner_email=owner_email
            )
            logger.info(f"Test alert verified. Incident ID: {incident_id}")
            return incident_id

        # 1. Convert alert data to a structured question for the crew
        # Search for historical knowledge (Previous RCA for the same issue)
        historical_rca = self.storage.get_last_rca_by_name(alert_name, owner_email)
        
        question = f"Alert: {alert_name}. Service: {service}. Description: {description}. Please investigate the root cause."
        
        if historical_rca:
            logger.info(f"Found historical RCA for {alert_name}. Providing context to agents.")
            question += f"\n\nHISTORICAL CONTEXT (Previous Investigation Results for this same alert name):\n{historical_rca}"
            question += "\n\nPlease check if the current issue matches the historical pattern or if it is a new root cause."

        try:
            # 2. Run the Multi-Agent Crew
            loop = asyncio.get_event_loop()
            # If crew initialization fails, this will throw
            crew_instance = self.get_crew(owner_email) 
            result_str = await loop.run_in_executor(None, crew_instance.debug, question)
            
            # 3. Store Incident
            incident_id = self.storage.save_incident(
                alert_name=alert_name,
                service=service,
                payload=alert_data,
                result=result_str,
                owner_email=owner_email
            )
            
            # 4. Notify all active channels
            active_channels = self.notifications.get_channels(owner_email)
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
                result=f"Investigation failed: {str(e)}. Please check system logs.",
                owner_email=owner_email
            )
            channels = self.notifications.get_channels(owner_email)
            if channels:
                nm = NotificationManager(channels)
                nm.broadcast(alert_name, service, f"Investigation failed: {str(e)}", incident_id)
            return incident_id

