from .aws_provider import AWSProvider
from .base_provider import MonitoringProvider
from .datadog_provider import DatadogProvider
from .local_provider import DefaultLocalProvider
from .newrelic_provider import NewRelicProvider
from .prometheus_provider import PrometheusProvider

PROVIDER_REGISTRY = {
    "aws": AWSProvider,
    "cloudwatch": AWSProvider,
    "datadog": DatadogProvider,
    "dd": DatadogProvider,
    "newrelic": NewRelicProvider,
    "new_relic": NewRelicProvider,
    "prometheus": PrometheusProvider,
    "prom": PrometheusProvider,
    "local": DefaultLocalProvider,
}


def normalize_provider_name(name: str | None) -> str | None:
    if not name:
        return None
    return str(name).strip().lower().replace("-", "_")


def create_provider(config, provider_name: str | None = None) -> MonitoringProvider:
    """Create a monitoring provider based on alert context or configured integrations."""
    normalized = normalize_provider_name(provider_name)
    provider_class = PROVIDER_REGISTRY.get(normalized or "")
    if provider_class is not None:
        return provider_class(config)

    for candidate in (DatadogProvider, NewRelicProvider, PrometheusProvider, AWSProvider):
        provider = candidate(config)
        if provider.is_configured():
            return provider

    return DefaultLocalProvider(config)


__all__ = [
    "MonitoringProvider",
    "AWSProvider",
    "DatadogProvider",
    "NewRelicProvider",
    "PrometheusProvider",
    "DefaultLocalProvider",
    "create_provider",
    "normalize_provider_name",
]
