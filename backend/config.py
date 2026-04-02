import os
import logging
from typing import List, Optional, Dict, Any, Union
from pathlib import Path

import yaml
import json
from pydantic import BaseModel, Field
from dotenv import load_dotenv

from utils.constants import ENV_VARS, DEFAULT_API_BASES

# Load environment variables from .env file
load_dotenv()
logger = logging.getLogger(__name__)

class LLMConfig(BaseModel):
    """Configuration for the LLM provider."""
    provider: str = Field("openai", description="LLM provider (openai, anthropic, google, ollama, etc.)")
    model_name: str = Field("gpt-4", alias="model", description="Model name for the provider")
    api_key: Optional[str] = Field(None, description="API key for the provider")
    api_base: Optional[str] = Field(None, description="Base URL for the API (for custom endpoints)")
    temperature: float = Field(0.1, description="Temperature for LLM generation")
    additional_params: Dict[str, Any] = Field(default_factory=dict, description="Additional provider-specific parameters")

    class Config:
        populate_by_name = True

class PhoenixConfig(BaseModel):
    """Configuration for Phoenix monitoring."""
    enabled: bool = Field(True, description="Enable Phoenix monitoring")
    host: str = Field("localhost", description="Phoenix host")
    port: int = Field(6006, description="Phoenix port")
    endpoint: str = Field("http://localhost:6006/v1/traces", description="OTLP endpoint for traces")
    launch_phoenix: bool = Field(True, description="Launch Phoenix app locally")
    headers: Dict[str, str] = Field(default_factory=dict, description="Additional headers for OTLP")

class ObservabilityConfig(BaseModel):
    """Configuration for observability sources."""
    prometheus_url: Optional[str] = Field(None, description="Prometheus server URL")
    loki_url: Optional[str] = Field(None, description="Loki server URL")
    jaeger_url: Optional[str] = Field(None, description="Jaeger/OTEL query URL")
    kubeconfig: Optional[str] = Field(None, description="Path to kubeconfig file")

class SlackConfig(BaseModel):
    """Configuration for Slack notifications."""
    webhook_url: Optional[str] = Field(None, description="Slack Webhook URL")
    channel: Optional[str] = Field(None, description="Target Slack channel")

class DatabaseConfig(BaseModel):
    """Configuration for incident storage database."""
    url: Optional[str] = Field(None, description="Database connection URL (PostgreSQL/SQLite)")

class AWSConfig(BaseModel):
    """Configuration for AWS services (CloudWatch)."""
    region: str = Field("us-east-1", description="AWS region")
    access_key_id: Optional[str] = Field(None, description="AWS access key ID")
    secret_access_key: Optional[str] = Field(None, description="AWS secret access key")
    webhook_secret: Optional[str] = Field(None, description="Secret token to validate incoming AWS SNS/CloudWatch webhooks")
    log_group: Optional[str] = Field(None, description="CloudWatch Logs group name for ECS services")
    log_group_prefix: Optional[str] = Field(None, description="Prefix for CloudWatch Logs groups (e.g. /ecs)")
    account_credentials: Dict[str, Any] = Field(default_factory=dict, description="Per-account AWS credentials mapping")



class NewRelicConfig(BaseModel):
    """Configuration for New Relic services."""
    account_id: Optional[str] = Field(None, description="New Relic account ID")
    api_key: Optional[str] = Field(None, description="New Relic user API key")
    webhook_secret: Optional[str] = Field(None, description="Secret token to validate incoming New Relic webhooks")

class DatadogConfig(BaseModel):
    """Configuration for Datadog services."""
    api_key: Optional[str] = Field(None, description="Datadog API key")
    app_key: Optional[str] = Field(None, description="Datadog application key")
    api_url: str = Field("https://api.datadoghq.com", description="Datadog API URL")

class CustomApiConfig(BaseModel):
    """Configuration for generic/custom API tools."""
    tool_name: str = Field("Custom Tool", description="Human-readable name for the tool")
    base_url: Optional[str] = Field(None, description="Base URL for the API")
    auth_header: str = Field("Authorization", description="The header name for authentication (e.g. Authorization, X-API-Key)")
    api_key: Optional[str] = Field(None, description="The API key/token value")
    auth_prefix: str = Field("Bearer", description="Prefix for the auth header value (e.g. Bearer, Token, or empty)")



class WebhookConfig(BaseModel):
    """Configuration for the Alert Receiver API."""
    host: str = Field("0.0.0.0", description="API host")
    port: int = Field(8000, description="API port")
    enabled: bool = Field(False, description="Enable Alert Receiver API")
    base_url: str = Field("http://localhost:8000", description="Base URL for generating webhook links (e.g. ALB DNS)")

    class Config:
        populate_by_name = True

class EmailConfig(BaseModel):
    """Configuration for SMTP email delivery."""
    smtp_host: str = Field("smtp.gmail.com", description="SMTP server host")
    smtp_port: int = Field(587, description="SMTP server port")
    smtp_user: Optional[str] = Field(None, description="SMTP username")
    smtp_pass: Optional[str] = Field(None, description="SMTP password")
    sender_email: Optional[str] = Field(None, description="Sender email address")

class DebuggerConfig(BaseModel):
    """Configuration for the multiagent debugger."""
    log_paths: List[str] = Field(default_factory=list, description="Paths to log files")
    code_path: Optional[str] = Field(None, description="Path to source code directory or file for analysis")
    llm: LLMConfig = Field(default_factory=LLMConfig, description="LLM configuration")
    phoenix: PhoenixConfig = Field(default_factory=PhoenixConfig, description="Phoenix monitoring configuration")
    observability: ObservabilityConfig = Field(default_factory=ObservabilityConfig, description="Observability configuration")
    email: EmailConfig = Field(default_factory=EmailConfig, description="Email delivery configuration")
    slack: SlackConfig = Field(default_factory=SlackConfig, description="Slack configuration")
    database: DatabaseConfig = Field(default_factory=DatabaseConfig, description="Database configuration")
    webhook: WebhookConfig = Field(default_factory=WebhookConfig, description="Webhook configuration")
    aws: AWSConfig = Field(default_factory=AWSConfig, description="AWS configuration")
    newrelic: NewRelicConfig = Field(default_factory=NewRelicConfig, description="New Relic configuration")
    datadog: DatadogConfig = Field(default_factory=DatadogConfig, description="Datadog configuration")
    custom_api: CustomApiConfig = Field(default_factory=CustomApiConfig, description="Custom API configuration")
    verbose: bool = Field(False, description="Enable verbose logging")
    analysis_mode: Optional[str] = Field(None, description="Log analysis mode: frequent, latest, or all")
    time_window_hours: Optional[int] = Field(None, description="Time window (in hours) for log analysis")
    max_lines: Optional[int] = Field(None, description="Maximum number of log lines to analyze")

    class Config:
        populate_by_name = True

def find_config_file() -> Optional[str]:
    """
    Look for a config file in common locations.
    Returns the path to the first config file found, or None if no config file is found.
    """
    # Common locations to check for config files
    locations = [
        "config.yaml",
        os.path.expanduser("~/.config/multiagent-debugger/config.yaml"),
        "/etc/multiagent-debugger/config.yaml",
    ]
    
    # Check if any environment variable points to a config file
    if os.environ.get("MULTIAGENT_DEBUGGER_CONFIG"):
        locations.insert(0, os.environ.get("MULTIAGENT_DEBUGGER_CONFIG"))
    
    # Return the first config file found
    for location in locations:
        if os.path.exists(location):
            return location
    
    return None

def get_env_api_key(provider: str) -> Optional[str]:
    """Get API key from environment variables for a specific provider."""
    provider_vars = ENV_VARS.get(provider.lower(), [])
    for var in provider_vars:
        key_name = var.get("key_name") if isinstance(var, dict) else str(var)
        if not key_name:
            continue
        if "API_KEY" in key_name:
            value = os.getenv(key_name)
            if value:
                return value
    # Compatibility fallback for Gemini/Google naming
    if provider.lower() in ("gemini", "google"):
        return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    return None

def get_env_api_base(provider: str) -> Optional[str]:
    """Get API base from environment variables for a specific provider."""
    provider_vars = ENV_VARS.get(provider.lower(), [])
    for var in provider_vars:
        key_name = var.get("key_name") if isinstance(var, dict) else str(var)
        if not key_name:
            continue
        if "API_BASE" in key_name or "ENDPOINT" in key_name:
            value = os.getenv(key_name)
            if value:
                return value
    return None

def resolve_llm_provider_from_env(
    preferred_provider: Optional[str] = None,
    current_model: Optional[str] = None,
) -> Optional[Dict[str, str]]:
    """Pick a usable LLM provider from available environment keys.

    Priority:
    1. Explicit/preferred provider, when its matching key exists
    2. Groq
    3. Gemini/Google
    4. OpenAI
    5. Anthropic
    """
    default_models = {
        "groq": "groq/llama-3.3-70b-versatile",
        "gemini": "gemini/gemini-2.0-flash",
        "openai": "gpt-4o-mini",
        "anthropic": "claude-3-5-sonnet-20240620",
    }

    provider_candidates = []
    normalized_preferred = (preferred_provider or "").lower()
    if normalized_preferred:
        provider_candidates.append(normalized_preferred)
    for candidate in ["groq", "gemini", "openai", "anthropic"]:
        if candidate not in provider_candidates:
            provider_candidates.append(candidate)

    for provider in provider_candidates:
        api_key = get_env_api_key(provider)
        if not api_key:
            continue

        model = current_model
        if provider == "gemini" and model and model.lower().startswith("gpt-"):
            model = None
        if provider == "groq" and model and not model.lower().startswith("groq/"):
            model = None
        if provider == "anthropic" and model and model.lower().startswith("gpt-"):
            model = None

        return {
            "provider": provider,
            "api_key": api_key,
            "model_name": model or default_models[provider],
        }

    return None

def validate_code_path(code_path: str) -> Optional[str]:
    """Validate the code_path configuration and return error message if invalid.
    
    Args:
        code_path: The code path to validate
        
    Returns:
        Error message if invalid, None if valid
    """
    if not code_path:
        return None
    
    # Security checks
    try:
        # Convert to absolute path for validation
        abs_path = os.path.abspath(code_path)
        
        # Check if path exists
        if not os.path.exists(abs_path):
            return f"Code path does not exist: {code_path}"
        
        # Security: prevent path traversal attacks
        if '..' in code_path or code_path.startswith('/'):
            # Allow absolute paths but validate they're not trying to escape
            if not abs_path.startswith('/'):
                return f"Invalid code path (potential security issue): {code_path}"
        
        # Check permissions
        if not os.access(abs_path, os.R_OK):
            return f"Code path is not readable: {code_path}"
        
        # Warn about sensitive directories
        sensitive_dirs = ['/etc', '/var', '/usr', '/bin', '/sbin', '/boot', '/dev', '/proc', '/sys']
        if any(abs_path.startswith(sensitive) for sensitive in sensitive_dirs):
            return f"Code path points to a sensitive system directory: {code_path}"
        
        return None
        
    except (OSError, ValueError) as e:
        return f"Error validating code path: {str(e)}"

def get_env_overrides() -> Dict[str, Any]:
    """
    Scans environment variables for RCA_ prefixed keys and maps them to config fields.
    Also supports standard infrastructure fallbacks (e.g., MONGODB_URI, DATABASE_URL).
    """
    overrides = {}
    valid_sections = [
        "llm", "phoenix", "observability", "slack", "database", 
        "webhook", "aws", "newrelic", "datadog", "custom_api", "email"
    ]
    
    # Standard Fallbacks Mapping (Standard Key -> (Section, Subkey))
    STANDARD_FALLBACKS = {
        "MONGODB_URI": ("database", "url"),
        "DATABASE_URL": ("database", "url"),
        "AWS_REGION": ("aws", "region"),
        "AWS_DEFAULT_REGION": ("aws", "region"),
        "AWS_ACCESS_KEY_ID": ("aws", "access_key_id"),
        "AWS_SECRET_ACCESS_KEY": ("aws", "secret_access_key"),
        "CW_REGION": ("aws", "region")
    }

    # 1. Process Standard Fallbacks first (lower precedence)
    for env_key, (section, subkey) in STANDARD_FALLBACKS.items():
        val = os.environ.get(env_key)
        if val and val.strip():
            if section not in overrides: overrides[section] = {}
            overrides[section][subkey] = val

    # 2. Process RCA_ Prefixed Overrides (higher precedence)
    for key, value in os.environ.items():
        if not key.startswith("RCA_"):
            continue
        
        parts = key[4:].lower().split("_")
        if not parts:
            continue
            
        section = None
        subkey = None
        
        if len(parts) > 1 and f"{parts[0]}_{parts[1]}" in valid_sections:
            section = f"{parts[0]}_{parts[1]}"
            subkey = "_".join(parts[2:])
        elif parts[0] in valid_sections:
            section = parts[0]
            subkey = "_".join(parts[1:])
        
        if not section or not subkey:
            continue

        if section not in overrides:
            overrides[section] = {}
            
        if subkey == "apikey": subkey = "api_key"
        if subkey == "model": subkey = "model_name"
        if subkey == "baseurl": subkey = "base_url"
        
        if value and value.strip():
            overrides[section][subkey] = value
        
    return overrides

def deep_merge(base: dict, overrides: dict) -> dict:
    """Recursively merges overrides into base dictionary."""
    for key, value in overrides.items():
        if isinstance(value, dict) and key in base and isinstance(base[key], dict):
            deep_merge(base[key], value)
        else:
            base[key] = value
    return base

def load_config(config_path: str = None) -> DebuggerConfig:
    """Load configuration from file and environment variables."""
    # If no config path is provided, try to find one
    if config_path is None:
        config_path = find_config_file()
        
    config_data = {}
    
    # 1. Start with defaults/empty
    # 2. Load from config file if provided
    if config_path and os.path.exists(config_path):
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f) or {}

    # 3. Apply RCA_ environment overrides (Precedence: Env > YAML)
    env_overrides = get_env_overrides()
    
    # Trace detected env overrides for debugging
    for section, subkeys in env_overrides.items():
        for subkey, val in subkeys.items():
            masked = f"{val[:5]}..." if val and len(val) > 5 else "SET"
            logger.info(f"DEBUG: Found Env Override: RCA_{section.upper()}_{subkey.upper()} = {masked}")
            
    config_data = deep_merge(config_data, env_overrides)

    # Parse JSON-based AWS account credential mappings if provided via env vars.
    aws_cfg = config_data.get("aws", {})
    acct_creds = aws_cfg.get("account_credentials")
    if isinstance(acct_creds, str):
        try:
            aws_cfg["account_credentials"] = json.loads(acct_creds)
        except Exception as e:
            logger.warning(f"Failed to parse aws.account_credentials JSON: {e}")
            aws_cfg["account_credentials"] = {}
    
    # 4. Handle Legacy Provider-specific API Key Overrides (Backward Compatibility)
    if "llm" not in config_data:
        config_data["llm"] = {}
    
    llm_config = config_data.get("llm", {})
    provider = llm_config.get("provider", "openai").lower()
    
    if not llm_config.get("api_key"):
        env_api_key = get_env_api_key(provider)
        if env_api_key:
            config_data["llm"]["api_key"] = env_api_key

    # Smart fallback: when the configured/default provider has no usable key,
    # select the safest available provider from environment keys.
    if not config_data["llm"].get("api_key"):
        current_model = config_data["llm"].get("model_name") or config_data["llm"].get("model")
        resolved_provider = resolve_llm_provider_from_env(provider, current_model)
        if resolved_provider and resolved_provider["provider"] != provider:
            logger.warning(
                "No usable API key found for provider '%s'. Auto-switching llm.provider to '%s'.",
                provider,
                resolved_provider["provider"],
            )
            config_data["llm"]["provider"] = resolved_provider["provider"]
            config_data["llm"]["api_key"] = resolved_provider["api_key"]
            config_data["llm"]["model_name"] = resolved_provider["model_name"]
            provider = resolved_provider["provider"]
            
    if not llm_config.get("api_base"):
        env_api_base = get_env_api_base(provider)
        if env_api_base:
            config_data["llm"]["api_base"] = env_api_base
        elif DEFAULT_API_BASES.get(provider):
            config_data["llm"]["api_base"] = DEFAULT_API_BASES[provider]

    # Fix None values in additional_params
    if config_data["llm"].get("additional_params") is None:
        config_data["llm"]["additional_params"] = {}
    
    # Set default analysis fields
    for field in ["analysis_mode", "time_window_hours", "max_lines"]:
        if field not in config_data:
            config_data[field] = None
    
    # Validate code_path
    code_path = config_data.get('code_path')
    if code_path:
        validation_error = validate_code_path(code_path)
        if validation_error:
            raise ValueError(f"Invalid code_path configuration: {validation_error}")
    
    # Create final config object
    return DebuggerConfig(**config_data)
