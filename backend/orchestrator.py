import asyncio
import logging
from typing import Dict, Any, List, Optional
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
        
        db_url = config.database.url if hasattr(config.database, 'url') else None
        
        # Diagnostic logging for storage initialization
        if db_url:
             masked_url = f"{db_url[:10]}...@{db_url.split('@')[-1]}" if '@' in db_url else db_url
             logger.info(f"Initializing Storage with DB URL: {masked_url}")
        else:
             logger.warning("Initializing Storage with NO Database URL (Falling back to local JSON)")

        self.storage = IncidentStorage(config.database)
        self.users = UserStorage(db_url)
        self.integrations = IntegrationStorage(db_url)
        self.webhooks = WebhookStorage(
            db_url=db_url,
            base_url=config.webhook.base_url
        )
        self.security = SecurityStorage(db_url)
        self.notifications = NotificationStorage(db_url)

    def _apply_integrations_to_config(self, owner_email: str, org_id: Optional[str] = None):
        """Map connected tool credentials to DebuggerConfig fields for an organization Pool."""
        saved = self.integrations.get_integrations(owner_email, org_id)
        
        # Mapping frontend tool IDs to Backend Config fields
        if 'aws' in saved:
            cfg = saved['aws']['config']
            if not self.config.aws.access_key_id: self.config.aws.access_key_id = cfg.get('awsAccessKey')
            if not self.config.aws.secret_access_key: self.config.aws.secret_access_key = cfg.get('awsSecretKey')
            if self.config.aws.region == 'us-east-1': # Only overwrite if default or not set
                 self.config.aws.region = cfg.get('awsRegion', 'us-east-1')
            if not self.config.aws.webhook_secret: self.config.aws.webhook_secret = cfg.get('awsWebhookSecretOptional')
            
        if 'newrelic' in saved:
            cfg = saved['newrelic']['config']
            if not self.config.newrelic.account_id: self.config.newrelic.account_id = cfg.get('nrAccountId')
            if not self.config.newrelic.api_key: self.config.newrelic.api_key = cfg.get('nrApiKey')
            if not self.config.newrelic.webhook_secret: self.config.newrelic.webhook_secret = cfg.get('newrelicWebhookSecretOptional')

        if 'prometheus' in saved:
            self.config.observability.prometheus_url = saved['prometheus']['config'].get('prometheusUrl')

        if 'datadog' in saved:
            cfg = saved['datadog']['config']
            if not self.config.datadog.api_key: self.config.datadog.api_key = cfg.get('ddApiKey')
            if not self.config.datadog.app_key: self.config.datadog.app_key = cfg.get('ddAppKey')
            if self.config.datadog.api_url == 'https://api.datadoghq.com':
                self.config.datadog.api_url = cfg.get('ddApiUrl', 'https://api.datadoghq.com')

        if 'custom_api' in saved:
            cfg = saved['custom_api']['config']
            self.config.custom_api.tool_name = cfg.get('toolName', 'Custom Tool')
            self.config.custom_api.base_url = cfg.get('baseUrl')
            self.config.custom_api.auth_header = cfg.get('authHeader', 'Authorization')
            self.config.custom_api.api_key = cfg.get('apiKey')
            self.config.custom_api.auth_prefix = cfg.get('authPrefix', 'Bearer')

    def get_crew(self, owner_email: str, org_id: Optional[str] = None):
        """Always apply fresh integrations for the Org Pool before returning/creating the crew."""
        self._apply_integrations_to_config(owner_email, org_id)
        # Re-initialize crew to pick up latest config changes from UI/Env
        try:
            from crew import DebuggerCrew
            return DebuggerCrew(self.config)
        except Exception as e:
            logger.error(f"Failed to initialize DebuggerCrew: {str(e)}")
            raise e
        
    async def investigate(self, alert_data: Dict[str, Any], owner_email: str = "system", org_id: Optional[str] = None):
        """
        Main orchestration loop for a single alert, scoped to an organization Pool.
        """
        alert_name = alert_data.get('labels', {}).get('alertname', 'Unknown Alert')
        service = alert_data.get('labels', {}).get('service', 'unknown-service')
        description = alert_data.get('annotations', {}).get('description', 'No description provided')
        account_id = alert_data.get('labels', {}).get('account')
        
        logger.info(f"Starting investigation for: {alert_name} in {service} | Org: {org_id}")
        
        # Special handling for Integration Wizard test alerts
        if alert_name == "ConnectionTest":
            incident_id = self.storage.save_incident(
                alert_name=alert_name,
                service=service,
                payload=alert_data,
                result="Verification Successful: Webhook endpoint is correctly receiving and processing signals.",
                owner_email=owner_email,
                org_id=org_id
            )
            logger.info(f"Test alert verified. Incident ID: {incident_id}")
            return incident_id

        # Skip re-processing if an open incident already exists for this alert+service.
        existing_incident = self.storage.find_open_incident(alert_name, service, owner_email, org_id)
        if existing_incident:
            existing_id = existing_incident.get("id")
            logger.info(
                "Skipping investigation for %s in %s: open incident already exists (%s).",
                alert_name,
                service,
                existing_id
            )
            return existing_id

        # 1. Convert alert data to a structured question for the crew
        # Search for historical knowledge (scoped to Pool)
        historical_rca = self.storage.get_last_rca_by_name(alert_name, owner_email, org_id)
        
        question = f"Alert: {alert_name}. Service: {service}. Description: {description}."
        if account_id:
            question += f" Account: {account_id}."
        question += " Please investigate the root cause."
        
        if historical_rca:
            logger.info(f"Found historical RCA for {alert_name}. Providing context to agents.")
            question += f"\n\nHISTORICAL CONTEXT (Previous Investigation Results for this same alert name):\n{historical_rca}"
            question += "\n\nPlease check if the current issue matches the historical pattern or if it is a new root cause."

        try:
            # 2. Run the Multi-Agent Crew
            # If crew initialization fails, this will throw
            crew_instance = self.get_crew(owner_email, org_id) 
            # Crew.kickoff() or crew.debug() depending on implementation
            # Assuming 'debug' for this specific flow
            loop = asyncio.get_event_loop()
            result_str = await loop.run_in_executor(None, crew_instance.debug, question)
            
            # 3. Store Incident with Org context
            incident_id = self.storage.save_incident(
                alert_name=alert_name,
                service=service,
                payload=alert_data,
                result=result_str,
                owner_email=owner_email,
                org_id=org_id
            )
            
            # 4. Notify all active channels (Scoped to Org)
            active_channels = self.notifications.get_channels(owner_email) # Org-aware in storage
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
            # Store a placeholder incident even on failure so the team sees the alert entry
            incident_id = self.storage.save_incident(
                alert_name=alert_name,
                service=service,
                payload=alert_data,
                result=f"Investigation failed: {str(e)}. Please check system logs for depth.",
                owner_email=owner_email,
                org_id=org_id
            )
            return incident_id
