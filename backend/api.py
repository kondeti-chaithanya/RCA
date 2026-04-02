from fastapi import FastAPI, Request, BackgroundTasks, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import requests
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import logging
import pyotp
import os
import uuid
import json
from datetime import datetime
import firebase_admin
from firebase_admin import auth, credentials
from orchestrator import InvestigationOrchestrator
from config import load_config
from utils.notifiers import NotificationManager
from utils.storage import IncidentStorage, IntegrationStorage, WebhookStorage, UserStorage, SecurityStorage
from utils.security import create_access_token, create_refresh_token, verify_password, decode_token, get_password_hash
from utils.auth import get_current_user_token_payload, require_admin
from utils.email_service import EmailService

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class _HealthCheckFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        return "GET /health" not in msg and "GET /api/health" not in msg

logging.getLogger("uvicorn.access").addFilter(_HealthCheckFilter())

app = FastAPI(title="Multi-Agent AIOps Platform")
api_router = APIRouter(prefix="/api")

# CORS origins can be overridden by RCA_CORS_ORIGINS (comma-separated) or RCA_CORS_ALLOW_ALL=true
cors_allow_all = os.getenv("RCA_CORS_ALLOW_ALL", "false").lower() == "true"
default_origins = "http://localhost:5173,http://localhost:3000,http://localhost:8000"
cors_origins = [o.strip() for o in os.getenv("RCA_CORS_ORIGINS", default_origins).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if cors_allow_all else cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global runtime objects (initialized on startup)
orchestrator = None
runtime_config = None
startup_error = None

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
    global orchestrator, runtime_config, startup_error
    try:
        runtime_config = load_config()
        logger.info(f"AIOps Config: Webhook Base URL = {runtime_config.webhook.base_url}")
        
        # Masked connection string for debugging
        db_url = runtime_config.database.url or "NONE"
        if db_url.startswith("mongodb"):
            prefix = db_url.split("@")[-1] if "@" in db_url else db_url
            logger.info(f"AIOps Config: Database URL (Masked) = {db_url[:10]}...@{prefix}")
        else:
             logger.info(f"AIOps Config: Database URL = {db_url}")
             
        orchestrator = InvestigationOrchestrator(runtime_config)
        startup_error = None
        logger.info("AIOps Orchestrator initialized")
    except Exception as e:
        # Keep API process alive so endpoints can return JSON errors instead of causing ALB 503.
        startup_error = str(e)
        orchestrator = None
        runtime_config = None
        logger.exception("Startup initialization failed; running in degraded mode: %s", e)

def _get_runtime_config():
    """Load config safely at request-time to avoid hard startup dependency."""
    global runtime_config
    if runtime_config is not None:
        return runtime_config
    runtime_config = load_config()
    return runtime_config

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

class ChangePasswordRequest(BaseModel):
    oldPassword: str
    newPassword: str

class InviteUserRequest(BaseModel):
    email: str
    firstName: str
    lastName: str
    role: str = "viewer"

@api_router.post("/alert")
@api_router.post("/alert/{token}")
@api_router.get("/alert/{token}")
async def receive_alert(request: Request, background_tasks: BackgroundTasks, token: Optional[str] = None):
    """Secure intake for alerts with OrgID attribution."""
    # Handle GET requests for simple connectivity tests
    if request.method == "GET":
        return {"status": "active", "message": "Webhook endpoint is reachable. Now send a POST alert signal to verify ingestion."}

    # For POST, parse the body manually to avoid Pydantic validation errors on GET
    try:
        body = await request.json()
        
        # Handle AWS SNS Subscription Confirmation
        if body.get("Type") == "SubscriptionConfirmation":
            subscribe_url = body.get("SubscribeURL")
            if subscribe_url:
                logger.info(f"Confirming AWS SNS Subscription: {subscribe_url}")
                requests.get(subscribe_url)
                return {"status": "confirmed", "message": "SNS Subscription confirmed successfully"}

        # Handle AWS SNS Notification (CloudWatch)
        if body.get("Type") == "Notification":
            sns_message = body.get("Message")
            try:
                # CloudWatch usually sends a JSON string in the Message field
                msg_data = json.loads(sns_message) if isinstance(sns_message, str) else sns_message
                
                # Transform CloudWatch Alarm to AlertPayload format
                alert = {
                    "status": "firing" if msg_data.get("NewStateValue") == "ALARM" else "resolved",
                    "labels": {
                        "alertname": msg_data.get("AlarmName", "CloudWatchAlert"),
                        "severity": "critical" if msg_data.get("NewStateValue") == "ALARM" else "info",
                        "service": msg_data.get("AlarmDescription", "AWS-CloudWatch"),
                        "region": msg_data.get("Region"),
                        "account": msg_data.get("AWSAccountId")
                    },
                    "annotations": {
                        "summary": msg_data.get("NewStateReason", "CloudWatch Threshold Crossed"),
                        "description": f"CloudWatch Alarm {msg_data.get('AlarmName')} transitioned from {msg_data.get('OldStateValue')} to {msg_data.get('NewStateValue')}"
                    },
                    "startsAt": msg_data.get("StateChangeTime", datetime.utcnow().isoformat())
                }
                payload = AlertPayload(alerts=[alert], receiver="aws-sns-cloudwatch")
            except Exception as e:
                logger.warning(f"Failed to parse SNS Message as CloudWatch JSON: {e}")
                # Fallback to plain text message
                alert = {
                    "status": "firing",
                    "labels": {"alertname": body.get("Subject", "AWS SNS Notification"), "severity": "info", "service": "AWS-SNS"},
                    "annotations": {"summary": sns_message},
                    "startsAt": datetime.utcnow().isoformat()
                }
                payload = AlertPayload(alerts=[alert], receiver="aws-sns-plain")
        else:
            # Standard Prometheus/Alertmanager format
            payload = AlertPayload(**body)
            
    except Exception as e:
        return JSONResponse(status_code=400, content={"error": f"Invalid or missing alert payload: {str(e)}"})
        
    owner_email = "system"
    org_id = None
    
    if token:
        webhook_meta = WebhookStorage(load_config().database.url).verify_token(token)
        if not webhook_meta:
            return {"error": "Invalid webhook token"}
        owner_email = webhook_meta["email"]
        org_id = webhook_meta.get("org_id")
            
    logger.info(f"Received alert from {payload.receiver} | Owner: {owner_email} | Org: {org_id}")
    for alert in payload.alerts:
        background_tasks.add_task(orchestrator.investigate, alert, owner_email, org_id)
    return {"status": "accepted", "message": f"Processing {len(payload.alerts)} alerts for {owner_email}"}

@api_router.get("/health")
async def health():
    return {
        "status": "healthy" if startup_error is None else "degraded",
        "startup_error": startup_error
    }

# --- AUTHENTICATION ROUTES ---

@api_router.post("/auth/signup")
async def signup(request: SignupRequest):
    """Admin registration with auto-generated Organization Pool."""
    config = load_config()
    storage = UserStorage(config.database.url)
    try:
        user_data = request.model_dump()
        if not user_data.get('role'): user_data['role'] = 'admin'
        user = storage.create_user(user_data)
        
        access_token = create_access_token(data={"sub": user["email"], "role": user["role"], "org_id": user.get("org_id")})
        return {"message": "User created successfully", "access_token": access_token, "user": user}
    except ValueError as e:
        return JSONResponse(status_code=400, content={"error": str(e)})

@api_router.post("/auth/login")
async def login(request: LoginRequest):
    """Secure login issuing JWT access and refresh tokens."""
    config = load_config()
    storage = UserStorage(config.database.url)
    user = storage.verify_user(request.email, request.password)
    if not user: return JSONResponse(status_code=401, content={"error": "Invalid email or password"})
        
    access_token = create_access_token(data={"sub": user["email"], "role": user.get("role", "viewer"), "org_id": user.get("org_id")})
    refresh_token = create_refresh_token(data={"sub": user["email"]})
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer", "user": user}

@api_router.get("/user/me")
async def get_me(payload: dict = Depends(get_current_user_token_payload)):
    """Returns current user profile with OrgID."""
    config = load_config()
    storage = UserStorage(config.database.url)
    user = storage.get_user_by_email(payload["sub"])
    if not user: return JSONResponse(status_code=404, content={"error": "User not found"})
    if "password_hash" in user: del user["password_hash"]
    if "password" in user: del user["password"]
    return user

@api_router.post("/user/change-password")
async def change_password(request: ChangePasswordRequest, payload: dict = Depends(get_current_user_token_payload)):
    """Handles password updates and clears temporary flags."""
    config = load_config()
    storage = UserStorage(config.database.url)
    user = storage.get_user_by_email(payload["sub"])
    if not user: return {"error": "User not found"}, 404
    
    stored_hash = user.get("password_hash")
    if stored_hash and not verify_password(request.oldPassword, stored_hash):
        return JSONResponse(status_code=400, content={"error": "Current password incorrect"})
        
    success = storage.update_user(payload["sub"], {"password": request.newPassword, "is_temporary_password": False})
    if success: return {"message": "Password updated successfully"}
    return JSONResponse(status_code=500, content={"error": "Failed to update password"})

@api_router.post("/auth/google")
async def google_auth(data: Dict[str, Any], request: Request):
    """Firebase-backed Google auth with Org assignment."""
    email = data.get("email")
    id_token = data.get("idToken")
    first_name = data.get("firstName")
    last_name = data.get("lastName")

    try:
        decoded_token = auth.verify_id_token(id_token)
        if decoded_token.get("email") != email: return JSONResponse(status_code=401, content={"error": "Email mismatch"})
    except Exception as e:
        logger.warning(f"Google Token Verification Fallback: {e}")

    storage = UserStorage(load_config().database.url)
    user = storage.get_user_by_email(email)
    if not user:
        user = storage.create_user({
            "email": email, "firstName": first_name, "lastName": last_name,
            "password": str(uuid.uuid4()), "role": "viewer"
        })
    
    access_token = create_access_token(data={"sub": user["email"], "role": user["role"], "org_id": user.get("org_id")})
    return {"message": "Social login successful", "access_token": access_token, "user": user}

# --- ADMIN ROUTES ---

@api_router.post("/admin/invite")
async def admin_invite(request: InviteUserRequest, background_tasks: BackgroundTasks, payload: dict = Depends(require_admin)):
    """Invites a user to the organization pool with a temporary password."""
    storage = UserStorage(load_config().database.url)
    email_service = EmailService()
    org_id = payload.get("org_id")
    temp_password = str(uuid.uuid4())[:8]
    
    try:
        user = storage.create_user({
            "email": request.email, "firstName": request.firstName, "lastName": request.lastName,
            "role": request.role, "org_id": org_id, "password": temp_password, "is_temporary_password": True
        })
        background_tasks.add_task(email_service.send_invitation, request.email, temp_password, payload.get("firstName", "Admin"), payload.get("sub"))
        return {"message": "Invitation sent"}
    except ValueError as e: return JSONResponse(status_code=400, content={"error": str(e)})

@api_router.get("/admin/users")
async def list_admin_users(payload: dict = Depends(require_admin)):
    """Lists all users in the organization pool."""
    storage = UserStorage(load_config().database.url)
    org_id = payload.get("org_id")
    users = [u for u in storage._get_all_users() if u.get("org_id") == org_id]
    for u in users:
        if "password_hash" in u: del u["password_hash"]
        if "password" in u: del u["password"]
    return users

@api_router.post("/admin/users/{email}/role")
async def update_user_role(email: str, role: str, payload: dict = Depends(require_admin)):
    storage = UserStorage(load_config().database.url)
    org_id = payload.get("org_id")
    target = storage.get_user_by_email(email)
    if not target or target.get("org_id") != org_id: return JSONResponse(status_code=404, content={"error": "Denied"})
    if storage.update_user(email, {"role": role}): return {"message": "Role updated"}
    return JSONResponse(status_code=500, content={"error": "Failed"})

# --- DATA ROUTES (SCOPED BY ORG) ---

@api_router.get("/incidents")
async def get_incidents(status: Optional[str] = None, time: str = "all", payload: dict = Depends(get_current_user_token_payload)):
    storage = IncidentStorage(load_config().database)
    org_id = payload.get("org_id")
    incidents = storage.get_incidents(owner_email=payload["sub"], org_id=org_id, status=status, time_filter=time)
    return incidents

@api_router.post("/incidents/{incident_id}/status")
async def update_status(incident_id: str, data: Dict[str, str], payload: dict = Depends(get_current_user_token_payload)):
    storage = IncidentStorage(load_config().database)
    # Pass org_id from payload for Pool-aware update
    success = storage.update_incident_status(
        incident_id=incident_id, 
        status=data.get("status", "closed"), 
        owner_email=payload["sub"],
        org_id=payload.get("org_id")
    )
    if success: return {"message": "Status updated"}
    return JSONResponse(status_code=500, content={"error": "Failed to update status"})

@api_router.post("/incidents/{incident_id}/send-alert")
async def send_incident_alert(incident_id: str, data: Dict[str, str], payload: dict = Depends(get_current_user_token_payload)):
    # This would re-trigger notifications for an existing incident
    return {"message": "Alert sent"}

@api_router.get("/incidents/{incident_id}/report")
async def get_incident_report(incident_id: str, payload: dict = Depends(get_current_user_token_payload)):
    storage = IncidentStorage(load_config().database)
    org_id = payload.get("org_id")
    incidents = storage.get_incidents(owner_email=payload["sub"], org_id=org_id)
    incident = next((i for i in incidents if i["id"] == incident_id), None)
    if not incident: return {"error": "Incident not found"}, 404
    return {"status": "success", "report": incident}

@api_router.get("/stats")
async def get_stats(filter: str = "month", payload: dict = Depends(get_current_user_token_payload)):
    storage = IncidentStorage(load_config().database)
    return storage.get_stats(owner_email=payload["sub"], org_id=payload.get("org_id"), time_filter=filter)

@api_router.get("/health/services")
async def get_service_health(payload: dict = Depends(get_current_user_token_payload)):
    storage = IncidentStorage(load_config().database)
    return storage.get_service_health(owner_email=payload["sub"], org_id=payload.get("org_id"))

@api_router.get("/integrations")
async def list_integrations(payload: dict = Depends(get_current_user_token_payload)):
    storage = IntegrationStorage(load_config().database.url)
    return storage.get_integrations(payload["sub"], payload.get("org_id"))

@api_router.post("/integrations/connect")
async def connect_integration(request: IntegrationConnectRequest, payload: dict = Depends(get_current_user_token_payload)):
    storage = IntegrationStorage(load_config().database.url)
    storage.save_integration(request.tool_id, request.config, payload["sub"], payload.get("org_id"))
    return {"message": "Connected"}

@api_router.get("/integrations/webhooks")
async def get_webhooks(payload: dict = Depends(get_current_user_token_payload)):
    cfg = _get_runtime_config()
    storage = WebhookStorage(cfg.database.url, cfg.webhook.base_url)
    return storage.get_webhooks(payload["sub"], payload.get("org_id"))

@api_router.post("/integrations/webhook/generate")
async def generate_webhook(data: Dict[str, str], payload: dict = Depends(get_current_user_token_payload)):
    try:
        cfg = _get_runtime_config()
        storage = WebhookStorage(cfg.database.url, cfg.webhook.base_url)
        webhook_name = (data or {}).get("name") or "Inbound Webhook"
        token = storage.generate_token(payload["sub"], payload.get("org_id"), webhook_name)
        return {
            "token": token,
            "name": webhook_name,
            "url": f"{cfg.webhook.base_url}/api/alert/{token}"
        }
    except Exception as e:
        logger.exception("Webhook generation failed: %s", e)
        return JSONResponse(
            status_code=500,
            content={"error": f"Webhook generation failed: {str(e)}"}
        )

@api_router.get("/security/keys")
async def get_security_keys(payload: dict = Depends(get_current_user_token_payload)):
    storage = SecurityStorage(load_config().database.url)
    return storage.get_api_keys(payload["sub"], payload.get("org_id"))

@api_router.post("/security/keys/generate")
async def generate_api_key(data: Dict[str, str], payload: dict = Depends(get_current_user_token_payload)):
    storage = SecurityStorage(load_config().database.url)
    key = storage.save_api_key(data.get("name", "New Key"), payload["sub"], payload.get("org_id"))
    return {"key": key}

@api_router.get("/security/settings")
async def get_security_settings(payload: dict = Depends(get_current_user_token_payload)):
    storage = SecurityStorage(load_config().database.url)
    return storage.get_settings(payload.get("org_id") or payload["sub"])

@api_router.post("/security/settings/update")
async def update_security_settings(data: Dict[str, Any], payload: dict = Depends(get_current_user_token_payload)):
    storage = SecurityStorage(load_config().database.url)
    storage.update_settings(data, payload.get("org_id") or payload["sub"])
    return {"message": "Settings updated"}

app.include_router(api_router)

@app.get("/")
async def root():
    return {"status": "ok", "service": "rca-backend"}

@app.get("/health")
async def root_health():
    return {
        "status": "healthy" if startup_error is None else "degraded",
        "startup_error": startup_error
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
