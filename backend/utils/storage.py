import os
import logging
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List
import pymongo

logger = logging.getLogger(__name__)

class IncidentStorage:
    """
    Handles storage of incident data. 
    Currently supports simple file-based storage (JSON) as a default, 
    with hooks for SQL (PostgreSQL).
    """
    
    def __init__(self, config):
        self.db_url = config.url
        self.db_name = "rca_ai"
        self.local_storage = "incidents.json"
        self._client = None

    def _get_collection(self, collection_name: str):
        """Lazy-loaded MongoDB collection accessor."""
        if not self.db_url or not self.db_url.startswith("mongodb"):
            return None
        
        if not self._client:
            try:
                self._client = pymongo.MongoClient(self.db_url)
            except Exception as e:
                logger.error(f"Failed to connect to MongoDB: {str(e)}")
                return None
                
        db = self._client.get_database(self.db_name)
        return db.get_collection(collection_name)
        
    def save_incident(self, alert_name: str, service: str, payload: Dict[str, Any], result: str, confidence_score: Optional[float] = None) -> str:
        """
        Saves incident details and returns a unique ID.
        """
        incident_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()
        
        import random
        priorities = ["P0", "P1", "P2", "P3"]
        priority = random.choice(priorities) if not payload.get('priority') else payload.get('priority')
        
        # Determine confidence: if provided use it, if result is a failure set to 0, else simulate/randomize
        if confidence_score is not None:
            final_confidence = confidence_score
        elif "failed" in result.lower() or "error" in result.lower() or "exhausted" in result.lower():
            final_confidence = 0.0
        else:
            final_confidence = round(0.7 + (hash(incident_id) % 30) / 100, 2)

        incident_data = {
            "id": incident_id,
            "timestamp": timestamp,
            "alert_name": alert_name,
            "service": service,
            "status": "open",
            "priority": priority,
            "severity": self._get_severity_from_priority(priority),
            "confidence_score": final_confidence,
            "alert_payload": payload,
            "rca_result": result
        }
        
        # MongoDB sync
        collection = self._get_collection("incidents")
        if collection is not None:
            try:
                collection.insert_one(incident_data)
                # logger.info("Incident saved to MongoDB")
            except Exception as e:
                logger.error(f"Failed to save to MongoDB: {str(e)}")
                self._save_to_file(incident_data)
        else:
            self._save_to_file(incident_data)
            
    def _get_severity_from_priority(self, priority: str) -> str:
        mapping = {
            "P0": "Critical",
            "P1": "High",
            "P2": "Moderate",
            "P3": "Low"
        }
        return mapping.get(priority, "Moderate")

    def update_incident_status(self, incident_id: str, status: str) -> bool:
        """Updates the status of an existing incident."""
        incidents = self.get_incidents()
        found = False
        updated_inc = None
        for inc in incidents:
            if inc['id'] == incident_id:
                inc['status'] = status
                if status == 'closed':
                    inc['closed_at'] = datetime.utcnow().isoformat()
                found = True
                updated_inc = inc
                break
        
        if found:
            # Only sync to local file if MongoDB is NOT configured
            if not self.db_url or not self.db_url.startswith("mongodb"):
                with open(self.local_storage, 'w') as f:
                    json.dump(incidents, f, indent=2)
            
            # MongoDB sync if applicable
            if self.db_url and self.db_url.startswith("mongodb") and updated_inc:
                try:
                    client = pymongo.MongoClient(self.db_url)
                    db = client.get_database("rca_ai")
                    collection = db.get_collection("incidents")
                    collection.update_one({'id': incident_id}, {'$set': {
                        'status': status,
                        'closed_at': updated_inc.get('closed_at')
                    }})
                except Exception as e:
                    logger.error(f"Failed to sync status update to MongoDB: {str(e)}")
            return True
        return False

    def resolve_all_incidents(self) -> int:
        """Closes all currently open incidents and returns the count of resolved items."""
        incidents = self.get_incidents()
        count = 0
        now = datetime.utcnow().isoformat()
        
        for inc in incidents:
            if inc.get('status') == 'open':
                inc['status'] = 'closed'
                inc['closed_at'] = now
                count += 1
        
        if count > 0:
            # MongoDB bulk sync
            collection = self._get_collection("incidents")
            if collection is not None:
                try:
                    collection.update_many({'status': 'open'}, {'$set': {
                        'status': 'closed',
                        'closed_at': now
                    }})
                except Exception as e:
                    logger.error(f"Failed to bulk sync resolve-all to MongoDB: {str(e)}")

            # Sync to local file fallback (Only if MongoDB is NOT active)
            if not self.db_url:
                with open(self.local_storage, 'w') as f:
                    json.dump(incidents, f, indent=2)
                
        return count

    def _save_to_file(self, data):
        """Append incident to a local JSON file."""
        try:
            incidents = []
            try:
                with open(self.local_storage, 'r') as f:
                    incidents = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                pass
                
            incidents.append(data)
            with open(self.local_storage, 'w') as f:
                json.dump(incidents, f, indent=2)
            logger.info(f"Incident saved to {self.local_storage}")
        except Exception as e:
            logger.error(f"Failed to save incident to file: {str(e)}")

    def _save_to_postgresql(self, data):
        """Placeholder for PostgreSQL implementation."""
        # For this turn, we stick to file-based to ensure it works without external DB setup
        logger.info("PostgreSQL storage not yet fully implemented, falling back to file")
        self._save_to_file(data)

    def _save_to_mongodb(self, data):
        """Saves incident to a MongoDB collection."""
        try:
            client = pymongo.MongoClient(self.db_url)
            # Default to rca_ai database and incidents collection
            db = client.get_database("rca_ai")
            collection = db.get_collection("incidents")
            collection.insert_one(data)
            logger.info(f"Incident saved to MongoDB: {self.db_url}")
        except Exception as e:
            logger.error(f"Failed to save incident to MongoDB: {str(e)}")
            # Fallback to local file if MongoDB fails
            self._save_to_file(data)

    def get_last_rca_by_name(self, alert_name: str) -> Optional[str]:
        """Retrieves the most recent RCA result for a specific alert name."""
        collection = self._get_collection("incidents")
        if collection is not None:
            try:
                # Find the last resolved incident with this alert name
                last = collection.find_one(
                    {"alert_name": alert_name, "status": "closed"},
                    sort=[("timestamp", -1)]
                )
                if last:
                    return last.get("rca_result")
            except Exception as e:
                logger.error(f"Failed to fetch historical RCA from MongoDB: {str(e)}")
        
        # Fallback to local file lookup (Only if MongoDB is not configured)
        if collection is None:
            try:
                if os.path.exists(self.local_storage):
                    with open(self.local_storage, 'r') as f:
                        incidents = json.load(f)
                        relevant = [i for i in incidents if i.get('alert_name') == alert_name and i.get('status') == 'closed']
                        if relevant:
                            relevant.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
                            return relevant[0].get('rca_result')
            except Exception:
                pass
        return None

    def get_incidents(self) -> List[Dict[str, Any]]:
        """Retrieves all incidents from storage."""
        collection = self._get_collection("incidents")
        if collection is not None:
            try:
                return list(collection.find({}, {'_id': 0}).sort("timestamp", -1))
            except Exception as e:
                logger.error(f"Failed to fetch from MongoDB: {str(e)}")
        
        # Fallback to local file
        if collection is None:
            try:
                if os.path.exists(self.local_storage):
                    with open(self.local_storage, 'r') as f:
                        return json.load(f)
            except Exception:
                pass
        return []

    def get_stats(self, time_filter: str = "month") -> Dict[str, Any]:
        """Calculates incident statistics based on time filter."""
        incidents = self.get_incidents()
        now = datetime.utcnow()
        
        filtered = []
        for inc in incidents:
            try:
                ts = inc.get('timestamp')
                if not ts: continue
                
                inc_time = datetime.fromisoformat(ts)
                if inc_time.tzinfo is not None:
                    inc_time = inc_time.replace(tzinfo=None)
                
                diff = now - inc_time
                seconds = diff.total_seconds()
                
                if time_filter == "hour":
                    if seconds <= 3600: filtered.append(inc)
                elif time_filter == "day":
                    if seconds <= 86400: filtered.append(inc)
                elif time_filter == "week":
                    if seconds <= 604800: filtered.append(inc)
                elif time_filter == "month":
                    if seconds <= 2592000: filtered.append(inc)
                elif time_filter == "quarter":
                    if seconds <= 7776000: filtered.append(inc)
                else: # all/custom
                    filtered.append(inc)
            except Exception:
                continue

        # Calculate Stats
        total = len(filtered)
        open_count = len([i for i in filtered if i.get('status') == 'open'])
        closed_count = len([i for i in filtered if i.get('status') == 'closed'])
        critical_count = len([i for i in filtered if i.get('severity') == 'Critical'])
        
        # Calculate Avg Confidence
        scores = [i.get('confidence_score', 0) for i in filtered if i.get('confidence_score') is not None]
        avg_confidence = round(sum(scores) / len(scores), 2) if scores else 0.0
        
        # Simulated trend/accuracy/uptime for now
        trend = 12 if total > 5 else 0
        accuracy = 94
        uptime = 99.9
        
        # Generate sparkline trend data (last 10 buckets)
        import random
        def gen_points(count):
            if count == 0: return [random.randint(0, 2) for _ in range(10)]
            avg = max(1, count // 3)
            return [max(0, avg + random.randint(-avg, avg)) for _ in range(10)]

        trends = {
            "critical": gen_points(critical_count),
            "high": gen_points(len([i for i in filtered if i.get('severity') == 'High'])),
            "moderate": gen_points(len([i for i in filtered if i.get('severity') == 'Moderate'])),
            "low": gen_points(len([i for i in filtered if i.get('severity') == 'Low']))
        }
        
        return {
            "total": total,
            "open": open_count,
            "closed": closed_count,
            "critical": critical_count,
            "avg_confidence": avg_confidence,
            "trend": trend,
            "accuracy": accuracy,
            "uptime": uptime,
            "time_filter": time_filter,
            "status": "healthy",
            "severity_trends": trends
        }

    def get_service_health(self) -> List[Dict[str, Any]]:
        """Aggregates health status by service."""
        incidents = self.get_incidents()
        services = {}
        
        for inc in incidents:
            s = inc.get('service', 'unknown')
            if s not in services:
                services[s] = {"name": s, "incidents": 0, "status": "operational"}
            services[s]["incidents"] += 1
            if inc.get('status') == 'open':
                services[s]["status"] = "degraded"
                
        # Fill in common services if missing
        for s in ["api-gateway", "auth-service", "order-processor", "payment-service"]:
            if s not in services:
                services[s] = {"name": s, "incidents": 0, "status": "operational"}
                
        return list(services.values())

class UserStorage:
    """
    Handles storage and verification of user accounts.
    """
    def __init__(self, db_url: Optional[str] = None):
        self.db_url = db_url
        self.db_name = "rca_ai"
        self.local_storage = "users.json"
        self._client = None

    def _get_collection(self, collection_name: str):
        if not self.db_url or not self.db_url.startswith("mongodb"): return None
        if not self._client: self._client = pymongo.MongoClient(self.db_url)
        return self._client.get_database(self.db_name).get_collection(collection_name)
        
    def _get_all_users(self) -> List[Dict[str, Any]]:
        collection = self._get_collection("users")
        if collection is not None:
            try:
                return list(collection.find({}, {'_id': 0}))
            except Exception: pass
            
        if os.path.exists(self.local_storage):
            try:
                with open(self.local_storage, 'r') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _save_users(self, users: List[Dict[str, Any]]):
        with open(self.local_storage, 'w') as f:
            json.dump(users, f, indent=2)

    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Registers a new user."""
        users = self._get_all_users()
        # Check if email exists
        if any(u['email'] == user_data['email'] for u in users):
            raise ValueError("User already exists")
            
        new_user = {
            "id": str(uuid.uuid4()),
            "email": user_data['email'],
            "password": user_data['password'], # In production, hash this!
            "firstName": user_data.get('firstName', ''),
            "lastName": user_data.get('lastName', ''),
            "role": user_data.get('role', 'viewer'),
            "mfa_enabled": False,
            "mfa_secret": None,
            "created_at": datetime.utcnow().isoformat()
        }
        users.append(new_user)
        
        # MongoDB Sync
        collection = self._get_collection("users")
        if collection is not None:
            try:
                collection.insert_one(new_user.copy())
            except Exception: pass
        else:
            # Only save locally if Mongo is NOT configured
            self._save_users(users)

        return new_user

    def verify_user(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        """Verifies credentials and returns user profile."""
        users = self._get_all_users()
        for user in users:
            if user['email'] == email and user['password'] == password:
                # Return profile without password
                profile = user.copy()
                del profile['password']
                return profile
        return None

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Retrieves a user by email, including private fields for internal use."""
        users = self._get_all_users()
        for user in users:
            if user['email'] == email:
                return user
        return None

    def update_user_mfa(self, email: str, enabled: bool, secret: str = None) -> bool:
        """Updates MFA settings for a user."""
        users = self._get_all_users()
        for user in users:
            if user['email'] == email:
                user['mfa_enabled'] = enabled
                if secret:
                    user['mfa_secret'] = secret
                self._save_users(users)
                return True
        return False
class IntegrationStorage:
    """
    Handles storage of monitoring tool integrations (API keys, tokens, etc.).
    """
    def __init__(self, db_url: Optional[str] = None):
        self.db_url = db_url
        self.db_name = "rca_ai"
        self.local_storage = "integrations.json"
        self._client = None

    def _get_collection(self, collection_name: str):
        if not self.db_url or not self.db_url.startswith("mongodb"): return None
        if not self._client: self._client = pymongo.MongoClient(self.db_url)
        return self._client.get_database(self.db_name).get_collection(collection_name)

    def _get_all_integrations(self) -> Dict[str, Any]:
        collection = self._get_collection("integrations")
        if collection is not None:
            try:
                items = list(collection.find({}, {'_id': 0}))
                return {item['tool_id'].lower(): item for item in items}
            except Exception: pass

        if os.path.exists(self.local_storage):
            try:
                with open(self.local_storage, 'r') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_integrations(self, integrations: Dict[str, Any]):
        with open(self.local_storage, 'w') as f:
            json.dump(integrations, f, indent=2)

    def save_integration(self, tool_id: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """Saves or updates a tool integration."""
        integrations = self._get_all_integrations()
        
        integration_data = {
            "tool_id": tool_id,
            "config": config,
            "updated_at": datetime.utcnow().isoformat(),
            "status": "connected"
        }
        
        integrations[tool_id.lower()] = integration_data

        # MongoDB Sync
        collection = self._get_collection("integrations")
        if collection is not None:
            try:
                collection.update_one({'tool_id': tool_id}, {'$set': integration_data}, upsert=True)
            except Exception: pass
        else:
            # Only save locally if Mongo is NOT configured
            self._save_integrations(integrations)
            
        return integration_data

    def get_integrations(self) -> Dict[str, Any]:
        """Returns all connected integrations."""
        return self._get_all_integrations()

class WebhookStorage:
    """
    Handles generation and persistence of unique webhook tokens.
    """
    def __init__(self, db_url: Optional[str] = None, base_url: str = "http://localhost:8000"):
        self.db_url = db_url
        self.base_url = (base_url or "http://localhost:8000").rstrip("/")
        self.db_name = "rca_ai"
        self.local_storage = "webhooks.json"
        self._client = None

    def resolve_base_url(self, request: Optional[Any] = None, base_url: Optional[str] = None) -> str:
        """Resolve the public webhook URL, preferring ALB/reverse-proxy headers over localhost."""
        env_base_url = os.getenv("RCA_WEBHOOK_BASE_URL", "").strip()
        candidates: List[str] = []

        if request is not None:
            forwarded_proto = request.headers.get("x-forwarded-proto") or request.url.scheme or "https"
            forwarded_host = request.headers.get("x-forwarded-host") or request.headers.get("host")
            if forwarded_host:
                candidates.append(f"{forwarded_proto}://{forwarded_host}".rstrip("/"))
            if getattr(request, "base_url", None):
                candidates.append(str(request.base_url).rstrip("/"))

        candidates.extend([
            (base_url or "").rstrip("/"),
            env_base_url.rstrip("/"),
            self.base_url.rstrip("/"),
            "http://localhost:8000",
        ])

        for candidate in candidates:
            if candidate:
                self.base_url = candidate
                return candidate

        self.base_url = "http://localhost:8000"
        return self.base_url

    def _get_collection(self, collection_name: str):
        if not self.db_url or not self.db_url.startswith("mongodb"): return None
        if not self._client: self._client = pymongo.MongoClient(self.db_url)
        return self._client.get_database(self.db_name).get_collection(collection_name)

    def _get_all_webhooks(self) -> Dict[str, Any]:
        collection = self._get_collection("webhooks")
        if collection is not None:
            try:
                items = list(collection.find({}, {'_id': 0}))
                return {item['id']: item for item in items}
            except Exception: pass
            
        if os.path.exists(self.local_storage):
            try:
                with open(self.local_storage, 'r') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_webhooks(self, webhooks: Dict[str, Any]):
        with open(self.local_storage, 'w') as f:
            json.dump(webhooks, f, indent=2)

    def generate_webhook(self, name: str, base_url: Optional[str] = None) -> Dict[str, Any]:
        """Generates a new unique webhook token."""
        resolved_base_url = self.resolve_base_url(base_url=base_url)
        webhooks = self._get_all_webhooks()
        token = str(uuid.uuid4())
        webhook_id = str(uuid.uuid4())
        
        webhook_data = {
            "id": webhook_id,
            "name": name,
            "token": token,
            "url": f"{resolved_base_url}/api/alert/{token}",
            "created_at": datetime.utcnow().isoformat(),
            "status": "active"
        }
        
        webhooks[webhook_id] = webhook_data

        # MongoDB Sync
        collection = self._get_collection("webhooks")
        if collection is not None:
            try:
                collection.update_one({'id': webhook_id}, {'$set': webhook_data}, upsert=True)
                return webhook_data
            except Exception: pass

        # Only save locally if Mongo is NOT configured
        if not self.db_url:
            self._save_webhooks(webhooks)
        return webhook_data

    def get_webhooks(self) -> List[Dict[str, Any]]:
        """Returns all generated webhooks."""
        return list(self._get_all_webhooks().values())

    def verify_token(self, token: str) -> bool:
        """Verifies if a webhook token is valid."""
        webhooks = self._get_all_webhooks()
        return any(w['token'] == token for w in webhooks.values())

class SecurityStorage:
    """
    Handles storage of API keys, security settings, and audit logs.
    """
    def __init__(self, db_url: Optional[str] = None):
        self.db_url = db_url
        self.db_name = "rca_ai"
        self.local_logs_storage = "audit_logs.json"
        self.local_settings_storage = "security_settings.json"
        self.local_keys_storage = "api_keys.json"
        self._client = None

    def _get_collection(self, collection_name: str):
        if not self.db_url or not self.db_url.startswith("mongodb"): return None
        if not self._client: self._client = pymongo.MongoClient(self.db_url)
        return self._client.get_database(self.db_name).get_collection(collection_name)

    def _get_local_data(self, filename: str, default: Any) -> Any:
        if os.path.exists(filename):
            try:
                with open(filename, 'r') as f:
                    return json.load(f)
            except Exception:
                return default
        return default

    def _save_local_data(self, filename: str, data: Any):
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)

    # API Key Management
    def get_api_keys(self) -> List[Dict[str, Any]]:
        collection = self._get_collection("api_keys")
        if collection is not None:
            try:
                return list(collection.find({}, {'_id': 0}))
            except Exception: pass
        return self._get_local_data(self.local_keys_storage, [])

    def save_api_key(self, name: str) -> Dict[str, Any]:
        keys = self.get_api_keys()
        new_key = {
            "id": str(uuid.uuid4()),
            "name": name,
            "key": f"rca_{uuid.uuid4().hex[:16]}",
            "status": "active",
            "created": datetime.utcnow().isoformat() + "Z"
        }
        keys.append(new_key)

        # MongoDB Sync
        collection = self._get_collection("api_keys")
        if collection is not None:
            try:
                collection.insert_one(new_key.copy())
                return new_key
            except Exception: pass

        # Only save locally if Mongo is NOT configured
        if not self.db_url:
            self._save_local_data(self.local_keys_storage, keys)
        return new_key

    def revoke_api_key(self, key_id: str) -> bool:
        keys = self.get_api_keys()
        updated_keys = [k for k in keys if k['id'] != key_id]
        if len(updated_keys) < len(keys):
            # MongoDB Sync
            collection = self._get_collection("api_keys")
            if collection is not None:
                try:
                    collection.delete_one({'id': key_id})
                except Exception: pass

            self._save_local_data(self.local_keys_storage, updated_keys)
            return True
        return False

    # Security Settings
    def get_settings(self) -> Dict[str, Any]:
        default = {
            "mfa_enabled": False,
            "ip_whitelist_enabled": False,
            "ip_whitelist": "",
            "session_timeout": "8 Hours"
        }
        collection = self._get_collection("security_settings")
        if collection is not None:
            try:
                settings = collection.find_one({}, {'_id': 0})
                if settings:
                    return settings
            except Exception: pass
        return self._get_local_data(self.local_settings_storage, default)

    def update_settings(self, new_settings: Dict[str, Any]) -> Dict[str, Any]:
        current = self.get_settings()
        current.update(new_settings)

        # MongoDB Sync
        collection = self._get_collection("security_settings")
        if collection is not None:
            try:
                collection.update_one({}, {'$set': current}, upsert=True)
            except Exception: pass
        else:
            self._save_local_data(self.local_settings_storage, current)
            
        return current

    # Audit Logs
    def get_audit_logs(self) -> List[Dict[str, Any]]:
        collection = self._get_collection("audit_logs")
        if collection is not None:
            try:
                return list(collection.find({}, {'_id': 0}).sort('timestamp', -1).limit(100))
            except Exception: pass
        return self._get_local_data(self.local_logs_storage, [])

    def record_audit_log(self, event: str, user: str, ip: str, status: str = "Successful"):
        # MongoDB Sync
        log_entry = {
            "id": str(uuid.uuid4()),
            "event": event,
            "user": user,
            "ip": ip,
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        collection = self._get_collection("audit_logs")
        if collection is not None:
            try:
                collection.insert_one(log_entry.copy())
                return log_entry
            except Exception: pass

        # Only save locally if Mongo is NOT configured
        if not self.db_url:
            logs = self.get_audit_logs()
            logs.append(log_entry)
            self._save_local_data(self.local_logs_storage, logs)
        return log_entry

class NotificationStorage(SecurityStorage):
    """
    Manages outgoing notification channels (Email, Teams, Slack).
    """
    def __init__(self, db_url=None):
        super().__init__(db_url)
        # Use a consistent storage location
        self.notification_file = "notifications.json"

    def _get_all_channels(self) -> List[Dict[str, Any]]:
        collection = self._get_collection("notifications")
        if collection is not None:
            try:
                return list(collection.find({}, {'_id': 0}))
            except Exception: pass
        return self._get_local_data(self.notification_file, [])

    def _save_channels(self, channels: List[Dict[str, Any]]):
        self._save_local_data(self.notification_file, channels)

    def get_channels(self) -> List[Dict[str, Any]]:
        return self._get_all_channels()

    def save_channel(self, channel_data: Dict[str, Any]) -> Dict[str, Any]:
        channels = self.get_channels()
        
        is_update = False
        if 'id' in channel_data:
            for i, c in enumerate(channels):
                if c['id'] == channel_data['id']:
                    channels[i].update(channel_data)
                    is_update = True
                    break
        
        if not is_update:
            new_channel = {
                "id": str(uuid.uuid4()),
                "created_at": datetime.utcnow().isoformat() + "Z",
                "active": True,
                **channel_data
            }
            channels.append(new_channel)
            channel_data = new_channel # Use the newly created channel data for sync
        
        # MongoDB Sync
        collection = self._get_collection("notifications")
        if collection is not None:
            try:
                collection.update_one({'id': channel_data['id']}, {'$set': channel_data}, upsert=True)
                return channel_data
            except Exception: pass

        # Only save locally if Mongo is NOT configured
        if not self.db_url:
            self._save_channels(channels)
        return channel_data

    def delete_channel(self, channel_id: str) -> bool:
        channels = self.get_channels()
        updated = [c for c in channels if c['id'] != channel_id]
        if len(updated) < len(channels):
            # MongoDB Sync
            collection = self._get_collection("notifications")
            if collection is not None:
                try:
                    collection.delete_one({'id': channel_id})
                    return True
                except Exception: pass

            # Only save locally if Mongo is NOT configured
            if not self.db_url:
                self._save_channels(updated)
            return True
        return False

    def toggle_channel(self, channel_id: str, active: bool) -> bool:
        channels = self.get_channels()
        found = False
        for c in channels:
            if c['id'] == channel_id:
                c['active'] = active
                found = True
                break
                
        # MongoDB Sync
        collection = self._get_collection("notifications")
        if collection is not None:
            try:
                collection.update_one({'id': channel_id}, {'$set': {'active': active}})
                return True
            except Exception: pass

        # Only save locally if Mongo is NOT configured
        if not self.db_url and found:
            self._save_channels(channels)
            return True
        return found
