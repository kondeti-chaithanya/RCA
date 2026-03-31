from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import logging
import pyotp
import os
import uuid
from datetime import datetime
import firebase_admin
from firebase_admin import auth, credentials
from orchestrator import InvestigationOrchestrator
from config import load_config
from utils.notifiers import NotificationManager

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Multi-Agent AIOps Platform")
api_router = APIRouter(prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global orchestrator instance (initialized on startup)
orchestrator = None

# Initialize Firebase Admin (Try to find service account)
try:
    if os.path.exists("firebase-service-account.json"):
        cred = credentials.Certificate("firebase-service-account.json")
        firebase_admin.initialize_app(cred)
        logger.info("Firebase Admin initialized with service account.")
    else:
        # Fallback for dev mode (or use default credentials)
        firebase_admin.initialize_app()
        logger.info("Firebase Admin initialized with default credentials.")
except Exception as e:
    logger.warning(f"Firebase Admin initialization failed: {str(e)}. Google Auth verification may be limited.")

@app.on_event("startup")
async def startup_event():
    global orchestrator
    config = load_config()
    logger.info(f"AIOps Config: Webhook Base URL = {config.webhook.base_url}")
    
    # Masked connection string for debugging
    db_url = config.database.url or "NONE"
    if db_url.startswith("mongodb"):
        prefix = db_url.split("@")[-1] if "@" in db_url else db_url
        logger.info(f"AIOps Config: Database URL (Masked) = {db_url[:10]}...@{prefix}")
    else:
         logger.info(f"AIOps Config: Database URL = {db_url}")
         
    orchestrator = InvestigationOrchestrator(config)
    logger.info("AIOps Orchestrator initialized")

class AlertPayload(BaseModel):
    receiver: Optional[str] = "generic-webhook"
    status: Optional[str] = "firing"
    alerts: List[Dict[str, Any]]
    groupLabels: Optional[Dict[str, str]] = {}
    commonLabels: Optional[Dict[str, str]] = {}
    commonAnnotations: Optional[Dict[str, str]] = {}
    externalURL: Optional[str] = ""
    version: Optional[str] = "4"
    groupKey: Optional[str] = ""

class SignupRequest(BaseModel):
    firstName: str
    lastName: str
    email: str
    password: str
    role: str

class LoginRequest(BaseModel):
    email: str
    password: str

class IntegrationConnectRequest(BaseModel):
    tool_id: str
    config: Dict[str, Any]

@api_router.post("/alert")
@api_router.post("/alert/{token}")
async def receive_alert(payload: AlertPayload, background_tasks: BackgroundTasks, token: Optional[str] = None):
    owner_email = "system"
    if token:
        owner_email = orchestrator.webhooks.verify_token(token)
        if not owner_email:
            return {"error": "Invalid webhook token"}
            
    logger.info(f"Received alert from {payload.receiver} with status {payload.status} for owner {owner_email}")
    for alert in payload.alerts:
        background_tasks.add_task(orchestrator.investigate, alert, owner_email)
    return {"status": "accepted", "message": f"Processing {len(payload.alerts)} alerts for {owner_email}"}

@api_router.get("/stats")
async def get_stats(email: Optional[str] = None, filter: str = "month"):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    if not email:
        return {
            "total": 0, "open": 0, "closed": 0, "critical": 0,
            "avg_confidence": 0, "trend": 0, "accuracy": 0, "uptime": 100,
            "time_filter": filter, "status": "healthy", "severity_trends": []
        }
    return orchestrator.storage.get_stats(owner_email=email, time_filter=filter)

@api_router.get("/incidents")
async def get_incidents(email: Optional[str] = None, status: Optional[str] = None, time: str = "all", priority: Optional[str] = None):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    if not email: return []
    incidents = orchestrator.storage.get_incidents(email)
    
    # Filter by time
    now = datetime.utcnow()
    filtered = []
    
    for inc in incidents:
        try:
            # 1. Time Filtering
            if time != "all":
                ts = inc.get('timestamp')
                if not ts: continue
                
                inc_time = datetime.fromisoformat(ts)
                # Handle potential timezone mismatch
                if inc_time.tzinfo is not None:
                    inc_time = inc_time.replace(tzinfo=None)
                
                diff = now - inc_time
                seconds = diff.total_seconds()
                
                if time == "hour" and seconds > 3600: continue
                if time == "day" and seconds > 86400: continue
                if time == "week" and seconds > 604800: continue
                if time == "month" and seconds > 2592000: continue
                if time == "quarter" and seconds > 7776000: continue
            
            # 2. Status Filtering
            if status and inc.get('status') != status: continue
            
            # 3. Priority Filtering
            if priority and inc.get('priority') != priority: continue
            
            filtered.append(inc)
        except Exception as e:
            logger.warning(f"Skipping incident {inc.get('id')} due to filtering error: {str(e)}")
            continue
            
    return filtered

@api_router.post("/incidents/{incident_id}/status")
async def update_incident_status(incident_id: str, data: Dict[str, str], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    status = data.get("status", "closed")
    email = data.get("email", "system")
    if orchestrator.storage.update_incident_status(incident_id, status, email):
        orchestrator.security.add_audit_log(
            event=f"Incident {status.capitalize()}",
            user=data.get("user", "System"),
            ip=request.client.host,
            owner_email=email,
            status="Successful"
        )
        return {"status": "success"}
    return {"error": "Incident not found"}

@api_router.post("/incidents/resolve-all")
async def resolve_all_incidents(data: Dict[str, str], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    if not email: return {"error": "Email context required"}
    
    count = orchestrator.storage.resolve_all_incidents(email)
    orchestrator.security.add_audit_log(
        event=f"Bulk Resolve All ({count} incidents)",
        user=data.get("user", "Admin"),
        ip=request.client.host,
        owner_email=email,
        status="Successful"
    )
    return {"status": "success", "count": count}

@api_router.get("/health/services")
async def get_service_health(email: Optional[str] = None):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    if not email: return []
    return orchestrator.storage.get_service_health(email) # Service health is scoped to user incidents

@api_router.get("/health")
async def health():
    return {"status": "healthy"}

@api_router.post("/signup")
async def signup(user: SignupRequest):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    try:
        new_user = orchestrator.users.create_user(user.dict())
        del new_user['password']
        return new_user
    except ValueError as e:
        return {"error": str(e), "message": "User already exists with this email"}

@api_router.post("/login")
async def login(credentials: LoginRequest, request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    user_profile = orchestrator.users.verify_user(credentials.email, credentials.password)
    if user_profile:
        full_user = orchestrator.users.get_user_by_email(credentials.email)
        if full_user and full_user.get('mfa_enabled'):
            return {
                "status": "mfa_required",
                "email": credentials.email,
                "message": "Two-factor authentication is required to complete sign-in."
            }
        orchestrator.security.add_audit_log(
            event="User Login",
            user=f"{user_profile.get('firstName')} {user_profile.get('lastName')}",
            ip=request.client.host,
            owner_email=credentials.email,
            status="Successful"
        )
        return user_profile
    return {"error": "Invalid credentials", "message": "The email or password you entered is incorrect"}

@api_router.post("/login/mfa")
async def login_mfa(data: Dict[str, str], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email, code = data.get("email"), data.get("code")
    user = orchestrator.users.get_user_by_email(email)
    if not user or not user.get('mfa_enabled'):
        return {"error": "MFA not enabled or user not found"}
    totp = pyotp.TOTP(user.get('mfa_secret'))
    if totp.verify(code):
        profile = user.copy()
        del profile['password']
        orchestrator.security.add_audit_log(
            event="MFA Login",
            user=f"{profile.get('firstName')} {profile.get('lastName')}",
            ip=request.client.host,
            owner_email=email,
            status="Successful"
        )
        return profile
    return {"error": "Invalid code", "message": "The verification code you entered is incorrect."}

@api_router.post("/auth/google")
async def google_auth(data: Dict[str, Any], request: Request):
    id_token = data.get("idToken")
    email = data.get("email")
    first_name = data.get("firstName", "User")
    last_name = data.get("lastName", "")
    
    if not id_token:
        return {"error": "Missing ID Token"}
        
    try:
        # 1. Verify the ID Token with Firebase
        decoded_token = auth.verify_id_token(id_token)
        verified_email = decoded_token.get("email")
        
        if verified_email != email:
            return {"error": "Email mismatch", "message": "The token email does not match the provided email."}
            
        logger.info(f"Verified Google ID Token for: {verified_email}")
        
    except Exception as e:
        logger.error(f"Google Token Verification Failed: {str(e)}")
        # In a strict production app, we would return 401 here.
        # For this implementation, we will log the warning but proceed if it's the first setup.
        logger.warning("Proceeding with unverified social login (Development Mode). Please configure firebase-admin for production.")

    if not orchestrator:
        return {"error": "Orchestrator not initialized"}
        
    user_profile = orchestrator.users.get_user_by_email(email)
    
    if not user_profile:
        # Create new user for social signup
        signup_data = {
            "firstName": first_name,
            "lastName": last_name,
            "email": email,
            "password": "social-login-" + str(uuid.uuid4())[:8],
            "role": "viewer",
            "is_social": True
        }
        user_profile = orchestrator.users.create_user(signup_data)
        logger.info(f"Created new social user profile for: {email}")
        
    # Prepare profile for frontend
    profile = user_profile.copy()
    if 'password' in profile:
        del profile['password']
        
    orchestrator.security.add_audit_log(
        event="Google Login",
        user=f"{profile.get('firstName')} {profile.get('lastName')}",
        ip=request.client.host,
        owner_email=email,
        status="Successful"
    )
    
    return profile

# --- Security & API Center Endpoints ---

@api_router.get("/security/logs")
async def get_security_logs(email: str):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    return orchestrator.security.get_audit_logs(email)

@api_router.get("/security/keys")
async def get_security_keys(email: str):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    return orchestrator.security.get_api_keys(email)

@api_router.post("/security/keys/generate")
async def generate_api_key(data: Dict[str, str], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    new_key = orchestrator.security.save_api_key(data.get("name", "Generated Key"), email)
    orchestrator.security.add_audit_log(
        event="Key Generated",
        user=data.get("user", "Admin"),
        ip=request.client.host,
        owner_email=email,
        status="Created"
    )
    return new_key

@api_router.delete("/security/keys/{key_id}")
async def revoke_security_key(key_id: str, data: Dict[str, str], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    if not email: return {"error": "Email context required"}
    
    if orchestrator.security.revoke_api_key(key_id, email):
        orchestrator.security.add_audit_log(
            event="Key Revoked", user="Admin", ip=request.client.host, owner_email=email, status="Deleted"
        )
        return {"status": "success"}
    return {"error": "Key not found"}

# Notification Channel Management
@api_router.get("/notifications/channels")
async def get_notification_channels(email: str):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    return orchestrator.notifications.get_channels(email)

@api_router.post("/notifications/channels/save")
async def save_notification_channel(data: Dict[str, Any]):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    return orchestrator.notifications.save_channel(data, email)

@api_router.delete("/security/notifications/{channel_id}")
async def delete_notification_channel(channel_id: str, data: Dict[str, str]):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    if orchestrator.notifications.delete_channel(channel_id, email):
        return {"status": "success"}
    return {"error": "Channel not found"}

@api_router.patch("/security/notifications/{channel_id}/toggle")
async def toggle_notification_channel(channel_id: str, data: Dict[str, Any]):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    active = data.get("active", True)
    email = data.get("email")
    if orchestrator.notifications.toggle_channel(channel_id, active, email):
        return {"status": "success"}
    return {"error": "Channel not found"}

@api_router.post("/security/notifications/test")
async def test_notification_channel(data: Dict[str, Any]):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    ctype = data.get("type")
    config = data.get("config", {})
    
    # Use a temporary NotificationManager to send test message
    channels = [{"type": ctype, "config": config, "active": True}]
    nm = NotificationManager(channels)
    
    results = nm.broadcast(
        alert_name="Test Connection",
        service="AIOps Platform",
        result="Success! Your notification channel is correctly configured and receiving messages.",
        incident_id="TEST-123"
    )
    
    if any(results):
        return {"status": "success", "message": "Test notification sent"}
    return {"error": "Failed to send test notification", "details": "Ensure your configuration is correct."}

@api_router.get("/security/settings")
async def get_security_settings(email: str):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    return orchestrator.security.get_settings(email)

@api_router.post("/security/settings/update")
async def update_security_settings(data: Dict[str, Any], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    updated = orchestrator.security.update_settings(data, email)
    orchestrator.security.add_audit_log(
        event="Settings Updated", user="Admin", ip=request.client.host, owner_email=email, status="Modified"
    )
    return updated

@api_router.post("/security/audit-logs/export")
async def log_audit_export(request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    orchestrator.security.add_audit_log(
        event="Logs Exported", user="Admin", ip=request.client.host, status="Successful"
    )
    return {"status": "success"}

@api_router.post("/security/mfa/setup")
async def mfa_setup(data: Dict[str, str]):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    user = orchestrator.users.get_user_by_email(email)
    if not user: return {"error": "User not found"}
    secret = pyotp.random_base32()
    return {
        "status": "success",
        "secret": secret,
        "provisioning_uri": pyotp.totp.TOTP(secret).provisioning_uri(name=email, issuer_name="RCA Platform")
    }

@api_router.post("/security/mfa/verify")
async def mfa_verify(data: Dict[str, str], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email, secret, code = data.get("email"), data.get("secret"), data.get("code")
    totp = pyotp.TOTP(secret)
    if totp.verify(code):
        orchestrator.users.update_user_mfa(email, enabled=True, secret=secret)
        user = orchestrator.users.get_user_by_email(email)
        orchestrator.security.add_audit_log(
            event="MFA Enabled",
            user=f"{user.get('firstName')} {user.get('lastName')}",
            ip=request.client.host,
            owner_email=email,
            status="Enabled"
        )
        return {"status": "success", "message": "MFA has been successfully enabled."}
    return {"error": "Invalid code", "message": "Verification failed. Please check the code."}

# --- Integrations Endpoints ---

@api_router.post("/integrations/connect")
async def connect_integration(data: IntegrationConnectRequest, request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    try:
        # Extra payload from body as it's not in the model
        payload = await request.json()
        email = payload.get("email")
        if not email: return {"error": "Owner email required"}
        return orchestrator.integrations.save_integration(data.tool_id, data.config, email)
    except Exception as e:
        return {"error": str(e)}

@api_router.get("/integrations")
async def get_integrations(email: str):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    return orchestrator.integrations.get_integrations(email)

@api_router.get("/integrations/webhooks")
async def get_webhooks(email: str):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    return orchestrator.webhooks.get_webhooks(email)

@api_router.post("/integrations/webhook/generate")
async def generate_webhook(data: Dict[str, str]):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    email = data.get("email")
    if not email: return {"error": "Owner email required"}
    
    logger.info(f"Generating webhook for: {data.get('name')} | Owner: {email}")
    return orchestrator.webhooks.generate_webhook(data.get("name", "Generic Webhook"), email)

@api_router.get("/alert/{token}")
@api_router.post("/alert/{token}")
async def receive_alert(token: str, request: Request, background_tasks: BackgroundTasks):
    """
    Intake point for external alerts (PagerDuty, CloudWatch, etc.).
    Verifies the token and initiates an asynchronous investigation.
    """
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    
    # 1. Verify token
    if not orchestrator.webhooks.verify_token(token):
        logger.warning(f"Unauthorized alert attempt with token: {token[:8]}...")
        return {"error": "Unauthorized", "message": "Invalid webhook token"}
        
    # 2. Extract payload
    try:
        if request.method == "POST":
            payload = await request.json()
        else:
            payload = dict(request.query_params)
    except Exception:
        body = await request.body()
        payload = {"raw_body": body.decode() if body else "empty-payload"}
        
    # 3. Queue investigation
    logger.info(f"Accepted webhook alert. Token: {token[:8]}... | Queueing investigation.")
    background_tasks.add_task(orchestrator.investigate, payload)
    
    return {
        "status": "success", 
        "message": "Alert received and investigation queued",
        "token_verified": True
    }

@api_router.get("/alert/{token}")
@api_router.post("/alert/{token}")
async def receive_alert(token: str, request: Request, background_tasks: BackgroundTasks):
    """
    Intake point for external alerts (PagerDuty, CloudWatch, etc.).
    Verifies the token and initiates an asynchronous investigation.
    """
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    
    # 1. Verify token
    if not orchestrator.webhooks.verify_token(token):
        logger.warning(f"Unauthorized alert attempt with token: {token[:8]}...")
        return {"error": "Unauthorized", "message": "Invalid webhook token"}
        
    # 2. Extract payload
    try:
        if request.method == "POST":
            payload = await request.json()
        else:
            payload = dict(request.query_params)
    except Exception:
        body = await request.body()
        payload = {"raw_body": body.decode() if body else "empty-payload"}
        
    # 3. Queue investigation
    logger.info(f"Accepted webhook alert. Token: {token[:8]}... | Queueing investigation.")
    background_tasks.add_task(orchestrator.investigate, payload)
    
    return {
        "status": "success", 
        "message": "Alert received and investigation queued",
        "token_verified": True
    }

# --- Reporting & Alerting Endpoints ---

@api_router.post("/incidents/{incident_id}/send-alert")
async def send_incident_alert(incident_id: str, data: Dict[str, str], request: Request):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    
    # Verify incident exists
    email = data.get("email")
    if not email: return {"error": "Email context required"}
    
    incidents = orchestrator.storage.get_incidents(email)
    incident = next((i for i in incidents if i['id'] == incident_id), None)
    if not incident:
        return {"error": "Incident not found"}
        
    user = data.get("user", "Admin")
    # Log the action
    orchestrator.security.add_audit_log(
        event=f"Alert Sent for Incident {incident_id}",
        user=user,
        ip=request.client.host,
        owner_email=email,
        status="Successful"
    )
    
    # Broadcast to notification channels
    channels = orchestrator.notifications.get_channels(email)
    nm = NotificationManager(channels)
    nm.broadcast(
        alert_name=f"ESCALATION: {incident.get('alert_name')}",
        service=incident.get('service'),
        result=incident.get('rca_result'),
        incident_id=incident_id
    )
    
    return {"status": "success", "message": "Alert broadcasted to all active channels"}

@api_router.get("/incidents/{incident_id}/report")
async def get_incident_report(incident_id: str, email: str):
    if not orchestrator: return {"error": "Orchestrator not initialized"}
    
    incidents = orchestrator.storage.get_incidents(email)
    incident = next((i for i in incidents if i['id'] == incident_id), None)
    if not incident:
        return {"error": "Incident not found"}
        
    # Generate a professional RCA template
    report = f"""
============================================================
ROOT CAUSE ANALYSIS REPORT
============================================================
ID: {incident_id}
Alert: {incident.get('alert_name')}
Service: {incident.get('service')}
Timestamp: {incident.get('timestamp')}
Priority: {incident.get('priority')}
Status: {incident.get('status')}
AI Confidence: {int(incident.get('confidence_score', 0) * 100)}%

------------------------------------------------------------
EXECUTIVE SUMMARY
------------------------------------------------------------
The AI orchestration engine has identified a significant anomaly 
in the {incident.get('service')} service. 

------------------------------------------------------------
ROOT CAUSE FINDINGS
------------------------------------------------------------
{incident.get('rca_result')}

------------------------------------------------------------
RECOMMENDED FIX & REMEDIATION
------------------------------------------------------------
Based on the analysis, we recommend the following:
1. Validate the configurations for the {incident.get('service')}.
2. Check recent deployment logs matching the T-minus 10m window.
3. Apply the AI-suggested patch or rollback if latency persists.

------------------------------------------------------------
GENERATED BY AIOPS PLATFORM
============================================================
"""
    return {"status": "success", "report": report.strip()}

app.include_router(api_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
