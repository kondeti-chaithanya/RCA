import os
import sys
from pprint import pprint

# Mock environment variable
os.environ["RCA_WEBHOOK_BASE_URL"] = "http://test-alb.aws.com"
os.environ["RCA_LLM_MODEL"] = "gemini-test"

from config import load_config

print("--- Testing load_config ---")
config = load_config()

print(f"LLM Model: {config.llm.model_name}")
print(f"Webhook Base URL: {config.webhook.base_url}")

if config.webhook.base_url == "http://test-alb.aws.com":
    print("SUCCESS: Webhook Base URL correctly overridden!")
else:
    print("FAILED: Webhook Base URL remains default.")

if config.llm.model_name == "gemini-test":
    print("SUCCESS: LLM Model correctly overridden!")
else:
    print("FAILED: LLM Model remains default.")
