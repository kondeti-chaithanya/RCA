import os
import logging
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List
import pymongo
try:
    import dns
    HAS_DNS = True
except ImportError:
    HAS_DNS = False

logger = logging.getLogger(__name__)

def get_security_utils():
    from .security import get_password_hash, verify_password
    return get_password_hash, verify_password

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

    def _get_all_incidents(self) -> List[Dict[str, Any]]:
        """Retrieves all incidents from MongoDB or local mirror."""
        collection = self._get_collection("incidents")
        if collection is not None:
            try:
                return list(collection.find({}, {'_id': 0}))
            except Exception as e:
                logger.warning(f"Failed to fetch incidents from MongoDB: {e}")
        
        if os.path.exists(self.local_storage):
            try:
                with open(self.local_storage, 'r') as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _save_all_incidents(self, incidents: List[Dict[str, Any]]):
        """Overwrites the local incidents.json mirror."""
        with open(self.local_storage, 'w') as f:
            json.dump(incidents, f, indent=2)

    def _normalize_confidence(self, value: Any) -> Optional[float]:
        """Normalize confidence into a 0..1 float."""
        if value is None:
            return None
        if isinstance(value, (int, float)):
            if value <= 1:
                return max(0.0, float(value))
            if value <= 100:
                return max(0.0, min(float(value) / 100.0, 1.0))
            return None
        if isinstance(value, str):
            s = value.strip().lower()
            if not s:
                return None
            if s in {"high", "h"}:
                return 0.8
            if s in {"medium", "med", "m"}:
                return 0.5
            if s in {"low", "l"}:
                return 0.2
            if s.endswith("%"):
                try:
                    pct = float(s.replace("%", "").strip())
                    return max(0.0, min(pct / 100.0, 1.0))
                except Exception:
                    return None
            try:
                num = float(s)
                return self._normalize_confidence(num)
            except Exception:
                return None
        return None

    def _compute_structured_confidence(self, payload: dict) -> float:
        """
        Derive a confidence score from the RCA structure when no explicit
        confidence field is present. Scores evidence richness and penalises
        known data-gap phrases in the conclusion.
        """
        score = 0.0

        root_block = payload.get("root_cause_analysis") or payload.get("rootCauseAnalysis") or {}
        findings = root_block.get("findings", {}) if isinstance(root_block, dict) else {}
        conclusion = root_block.get("conclusion", {}) if isinstance(root_block, dict) else {}
        classification = root_block.get("error_classification", {}) if isinstance(root_block, dict) else {}
        solutions = payload.get("actionable_solutions", {})

        # Base: structured RCA block present
        if root_block:
            score += 0.15

        # Error type classified
        if isinstance(classification, dict) and classification.get("type"):
            score += 0.10

        # Service identified
        if isinstance(classification, dict) and classification.get("service"):
            score += 0.05

        # Findings richness — up to +0.20 for 5 populated fields
        if isinstance(findings, dict):
            populated = sum(1 for v in findings.values() if v and str(v).strip())
            score += min(0.20, populated * 0.04)

        # Actionable solutions — up to +0.16 for 4 tasks
        if isinstance(solutions, dict):
            tasks = [
                v for v in solutions.values()
                if isinstance(v, dict) and (v.get("task") or v.get("action"))
            ]
            score += min(0.16, len(tasks) * 0.04)

        # Recent data points present
        recent_dp = findings.get("recent_data_points", {}) if isinstance(findings, dict) else {}
        if isinstance(recent_dp, dict) and recent_dp.get("data_point") is not None:
            score += 0.10

        # Threshold settings with actual values
        threshold = findings.get("threshold_settings", {}) if isinstance(findings, dict) else {}
        if isinstance(threshold, dict) and threshold.get("current_threshold") is not None:
            score += 0.05

        # Tracing evidence
        trace = findings.get("trace_analysis", {}) if isinstance(findings, dict) else {}
        if isinstance(trace, dict):
            aws_xray = trace.get("aws_xray", {})
            if isinstance(aws_xray, dict):
                if aws_xray.get("trace_found") is True:
                    score += 0.10
                elif aws_xray.get("trace_found") is False:
                    score -= 0.05

        # Penalise data-gap phrases in conclusion text
        conclusion_text = ""
        if isinstance(conclusion, dict):
            conclusion_text = " ".join(str(v) for v in conclusion.values()).lower()
        elif isinstance(conclusion, str):
            conclusion_text = conclusion.lower()
        gap_phrases = [
            "no metrics data", "no data retrieved", "no traces", "no trace",
            "further investigation required", "unable to retrieve", "not available",
        ]
        penalty = sum(0.05 for phrase in gap_phrases if phrase in conclusion_text)
        score -= min(penalty, 0.20)

        return round(max(0.15, min(0.95, score)), 2)

    def _extract_confidence_score(self, result: Any) -> Optional[float]:
        """Attempt to infer a confidence score from the RCA result payload."""
        try:
            payload = result
            if isinstance(result, str):
                txt = result.strip()
                # Strip markdown fences if present
                import re as _re
                fence_match = _re.search(r"```(?:json)?\s*([\s\S]*?)```", txt, _re.IGNORECASE)
                if fence_match:
                    txt = fence_match.group(1).strip()
                if txt.startswith("{") and txt.endswith("}"):
                    try:
                        payload = json.loads(txt)
                    except Exception:
                        payload = result

            if isinstance(payload, dict):
                for key in ("confidence_score", "confidence", "confidence_level", "confidenceLevel"):
                    if key in payload:
                        normalized = self._normalize_confidence(payload.get(key))
                        if normalized is not None:
                            return normalized

                # Common nested confidence/evidence fields
                def extract_evidence_quality(obj: Any) -> Optional[float]:
                    if not isinstance(obj, dict):
                        return None
                    for key in ("evidence_quality", "evidenceQuality"):
                        if key in obj:
                            return self._normalize_confidence(obj.get(key))
                    return None

                root_block = payload.get("root_cause_analysis") or payload.get("rootCauseAnalysis")
                if isinstance(root_block, dict):
                    nested_conf = extract_evidence_quality(root_block) or self._normalize_confidence(
                        root_block.get("confidence") or root_block.get("confidence_level")
                    )
                    if nested_conf is not None:
                        return nested_conf

                    findings = root_block.get("findings", {})
                    if isinstance(findings, dict):
                        summary = findings.get("metrics_evidence_summary")
                        if isinstance(summary, dict) and summary:
                            values = [str(v).lower() for v in summary.values()]
                            missing = sum(
                                1 for v in values
                                if "no data" in v or "unable" in v or "missing" in v or "not available" in v
                            )
                            ratio = missing / max(len(values), 1)
                            if ratio >= 0.8:
                                return 0.2
                            if ratio >= 0.4:
                                return 0.5
                            return 0.8

                # Recursively scan nested dicts for confidence fields
                def walk(obj):
                    if isinstance(obj, dict):
                        for k, v in obj.items():
                            if k in ("confidence_score", "confidence", "confidence_level", "confidenceLevel"):
                                norm = self._normalize_confidence(v)
                                if norm is not None:
                                    return norm
                            found = walk(v)
                            if found is not None:
                                return found
                    elif isinstance(obj, list):
                        for item in obj:
                            found = walk(item)
                            if found is not None:
                                return found
                    return None

                explicit = walk(payload)
                if explicit is not None:
                    return explicit

                # No explicit confidence field found — derive from RCA structure
                return self._compute_structured_confidence(payload)

            if isinstance(payload, str):
                import re
                match = re.search(r"confidence[^0-9]*([0-9]{1,3}(?:\.[0-9]+)?)%?", payload, re.IGNORECASE)
                if match:
                    return self._normalize_confidence(match.group(1))
        except Exception:
            return None
        return None
        
    def save_incident(self, alert_name: str, service: str, payload: Dict[str, Any], result: str, owner_email: str = "system", org_id: Optional[str] = None, confidence_score: Optional[float] = None) -> str:
        """
        Saves incident details with organization scoping.
        """
        incident_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat()
        effective_confidence = confidence_score
        if effective_confidence is None:
            effective_confidence = self._extract_confidence_score(result)
        if effective_confidence is None:
            effective_confidence = 0.0
        
        incident_data = {
            "id": incident_id,
            "owner_email": owner_email,
            "org_id": org_id,
            "timestamp": timestamp,
            "alert_name": alert_name,
            "service": service,
            "status": "open",
            "priority": payload.get('priority', 'P2'),
            "severity": self._get_severity_from_priority(payload.get('priority', 'P2')),
            "confidence_score": effective_confidence,
            "alert_payload": payload,
            "rca_result": result
        }
        
        # MongoDB Primary Persistence
        collection = self._get_collection("incidents")
        if collection is not None:
            try:
                collection.insert_one(incident_data)
                # Success in DB, also mirror to local for redundancy if desired
                self._save_to_file(incident_data)
                return incident_id
            except Exception as e:
                logger.error(f"CRITICAL: Failed to save to MongoDB: {str(e)}")
                # Even if DB fails, we have the local backup, but we must notify
                self._save_to_file(incident_data)
                return incident_id
        else:
            # Fallback for local-only dev mode
            self._save_to_file(incident_data)
            return incident_id
            
    def _get_severity_from_priority(self, priority: str) -> str:
        mapping = {
            "P0": "Critical",
            "P1": "High",
            "P2": "Moderate",
            "P3": "Low"
        }
        return mapping.get(priority, "Moderate")

    def update_incident_status(self, incident_id: str, status: str, owner_email: str, org_id: Optional[str] = None) -> bool:
        """Updates the status of an existing incident, scoped to the Pool (Org) or Individual."""
        # Use Pool-aware fetch
        incidents = self.get_incidents(owner_email, org_id)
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
            # MongoDB sync if applicable
            collection = self._get_collection("incidents")
            if collection is not None:
                try:
                    # Enforce Pool scoping for the update
                    query = {'id': incident_id}
                    if org_id: query['org_id'] = org_id
                    else: query['owner_email'] = owner_email
                    
                    collection.update_one(query, {'$set': {
                        'status': status,
                        'closed_at': updated_inc.get('closed_at')
                    }})
                except Exception as e:
                    logger.error(f"Failed to sync status update to MongoDB: {str(e)}")
            
            # Local file sync fallback
            else:
                try:
                    if os.path.exists(self.local_storage):
                        with open(self.local_storage, 'r') as f:
                            all_inc = json.load(f)
                            for i, inc in enumerate(all_inc):
                                match = (inc['id'] == incident_id)
                                if org_id: match = match and (inc.get('org_id') == org_id)
                                else: match = match and (inc.get('owner_email') == owner_email)
                                
                                if match:
                                    all_inc[i]['status'] = status
                                    if status == 'closed':
                                        all_inc[i]['closed_at'] = updated_inc.get('closed_at')
                                    break
                            with open(self.local_storage, 'w') as f:
                                json.dump(all_inc, f, indent=2)
                except Exception: pass
            return True
        return False

    def resolve_all_incidents(self, owner_email: str, org_id: Optional[str] = None) -> int:
        """Closes all currently open incidents for the Pool (Org) and returns count."""
        incidents = self.get_incidents(owner_email, org_id)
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
                    query = {'status': 'open'}
                    if org_id: query['org_id'] = org_id
                    else: query['owner_email'] = owner_email
                    
                    collection.update_many(query, {'$set': {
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

    def _save_to_file(self, data: Dict[str, Any]):
        """Append incident to a local JSON file for secondary persistence."""
        try:
            # Create a serializable copy (handles MongoDB ObjectId)
            serializable_data = data.copy()
            if '_id' in serializable_data:
                serializable_data['_id'] = str(serializable_data['_id'])
            
            incidents = self._get_all_incidents()
            # Ensure the mirror doesn't grow indefinitely if MongoDB is out of sync
            # but for now, we follow the append logic
            incidents.append(serializable_data)
            self._save_all_incidents(incidents)
        except Exception as e:
            logger.error(f"Failed to save incident to local mirror: {str(e)}")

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

    def get_last_rca_by_name(self, alert_name: str, owner_email: str, org_id: Optional[str] = None) -> Optional[str]:
        """Retrieves the most recent RCA result for a given alert name, scoped to the Pool (Org)."""
        collection = self._get_collection("incidents")
        if collection is not None:
            try:
                # Scoped to Org (Pool) if available, otherwise User
                query = {"alert_name": alert_name, "status": "closed"}
                if org_id: query["org_id"] = org_id
                else: query["owner_email"] = owner_email
                
                last = collection.find_one(query, sort=[("timestamp", -1)])
                if last:
                    return last.get("rca_result")
            except Exception as e:
                logger.error(f"Failed to fetch historical RCA from MongoDB: {str(e)}")
        
        # Fallback to local file lookup
        try:
            if os.path.exists(self.local_storage):
                with open(self.local_storage, 'r') as f:
                    incidents = json.load(f)
                    if org_id:
                        relevant = [i for i in incidents if i.get('alert_name') == alert_name and i.get('status') == 'closed' and i.get('org_id') == org_id]
                    else:
                        relevant = [i for i in incidents if i.get('alert_name') == alert_name and i.get('status') == 'closed' and i.get('owner_email') == owner_email]
                        
                    if relevant:
                        relevant.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
                        return relevant[0].get('rca_result')
        except Exception:
            pass
        return None

    def find_open_incident(self, alert_name: str, service: str, owner_email: str, org_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Find an open incident by alert name + service, scoped to Pool (Org) or User."""
        collection = self._get_collection("incidents")
        query = {"alert_name": alert_name, "service": service, "status": "open"}
        if org_id:
            query["org_id"] = org_id
        else:
            query["owner_email"] = owner_email

        if collection is not None:
            try:
                return collection.find_one(query, sort=[("timestamp", -1)], projection={'_id': 0})
            except Exception as e:
                logger.error(f"Failed to fetch open incident from MongoDB: {str(e)}")

        try:
            if os.path.exists(self.local_storage):
                with open(self.local_storage, 'r') as f:
                    incidents = json.load(f)
                    relevant = [
                        i for i in incidents
                        if i.get('alert_name') == alert_name
                        and i.get('service') == service
                        and i.get('status') == 'open'
                        and (i.get('org_id') == org_id if org_id else i.get('owner_email') == owner_email)
                    ]
                    if relevant:
                        relevant.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
                        return relevant[0]
        except Exception:
            pass
        return None

    def get_incidents(self, owner_email: Optional[str] = None, org_id: Optional[str] = None, status: Optional[str] = None, time_filter: str = "all") -> List[Dict[str, Any]]:
        """Retrieves incidents filtered by organization Pool or individual owner."""
        incidents = self._get_all_incidents()
        
        # Filter by Org (Pool) if available, otherwise by User
        if org_id:
            filtered = [i for i in incidents if i.get('org_id') == org_id]
        elif owner_email:
            filtered = [i for i in incidents if i.get('owner_email') == owner_email]
        else:
            filtered = incidents

        # Post-filter by Status and Time
        if status:
            filtered = [i for i in filtered if i.get('status') == status]

        if time_filter == "all":
            return filtered

        now = datetime.utcnow()
        result = []
        for inc in filtered:
            try:
                ts = inc.get('timestamp')
                if not ts: continue
                inc_time = datetime.fromisoformat(ts).replace(tzinfo=None)
                diff = (now - inc_time).total_seconds()
                
                if time_filter == "hour" and diff <= 3600: result.append(inc)
                elif time_filter == "day" and diff <= 86400: result.append(inc)
                elif time_filter == "week" and diff <= 604800: result.append(inc)
                elif time_filter == "month" and diff <= 2592000: result.append(inc)
                elif time_filter == "quarter" and diff <= 7776000: result.append(inc)
            except Exception: continue
        return result

    def get_stats(self, owner_email: Optional[str] = None, org_id: Optional[str] = None, time_filter: str = "all") -> Dict[str, Any]:
        """Calculates dashboard statistics for the organization Pool or individual."""
        # Reuse get_incidents to fetch the base data scoped to the Pool
        filtered = self.get_incidents(owner_email, org_id, time_filter=time_filter)
        incidents = self.get_incidents(owner_email, org_id) # For total uptime context
        
        # Calculate Metrics
        total = len(filtered)
        open_count = len([i for i in filtered if i.get('status') == 'open'])
        closed_count = len([i for i in filtered if i.get('status') == 'closed'])
        critical_count = len([i for i in filtered if i.get('severity') == 'Critical'])
        
        # Confidence & Accuracy
        scores = [i.get('confidence_score', 0) for i in filtered if i.get('confidence_score') is not None]
        avg_confidence = round(sum(scores) / len(scores), 2) if scores else 0.0
        non_zero_scores = [s for s in scores if s > 0]
        accuracy = round((sum(non_zero_scores) / len(non_zero_scores)) * 100, 1) if non_zero_scores else 0.0
        
        # Uptime simulation
        total_attempts = len(incidents)
        failures = len([i for i in incidents if "failed" in i.get('rca_result', '').lower()])
        uptime = round(((total_attempts - failures) / total_attempts) * 100, 1) if total_attempts > 0 else 99.9
        
        import random
        def gen_points(count):
            avg = max(1, count // 3) if count > 0 else 1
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
            "accuracy": accuracy,
            "uptime": min(uptime, 99.9),
            "time_filter": time_filter,
            "status": "healthy" if uptime > 95 else "degraded",
            "severity_trends": trends
        }


    def get_service_health(self, owner_email: str, org_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Aggregates health status by service for the organization Pool."""
        incidents = self.get_incidents(owner_email, org_id)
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
        if not self.db_url or not self.db_url.startswith("mongodb"):
             # print(f"DEBUG: UserStorage MongoDB NOT Configured. db_url Type: {type(self.db_url)}")
             if not self.db_url:
                  logger.warning(f"UserStorage: db_url is None or Empty. Skipping MongoDB connection.")
             elif not self.db_url.startswith("mongodb"):
                  logger.warning(f"UserStorage: db_url '{self.db_url[:10]}...' does not start with 'mongodb'. Skipping.")
             return None
            
        if not self._client:
            try:
                # Critical check for Atlas protocol support
                if "+srv" in self.db_url and not HAS_DNS:
                    logger.error("CRITICAL: MongoDB Atlas connection (+srv) requires 'dnspython' package. Please check: pip list | grep dnspython")
                    return None
                    
                # Add timeouts to prevent long hangs (especially with Atlas)
                self._client = pymongo.MongoClient(
                    self.db_url, 
                    serverSelectionTimeoutMS=5000, 
                    connectTimeoutMS=5000,
                    appName="RCA-Platform"
                )
                # Verify connection immediately
                self._client.admin.command('ping')
                logger.info(f"Successfully connected to MongoDB for {collection_name}")
            except Exception as e:
                logger.error(f"CRITICAL: MongoDB connection failed for {collection_name}: {e}")
                self._client = None
                return None
                
        return self._client.get_database(self.db_name).get_collection(collection_name)
        
    def _get_all_users(self) -> List[Dict[str, Any]]:
        collection = self._get_collection("users")
        if collection is not None:
            try:
                users = list(collection.find({}, {'_id': 0}))
                # logger.info(f"Retrieved {len(users)} users from MongoDB")
                return users
            except Exception as e:
                logger.warning(f"Failed to fetch users from MongoDB: {e}. Falling back to local mirror.")
            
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
        """Registers a new user, normalizing the email."""
        email = user_data['email'].strip().lower()
        users = self._get_all_users()
        if any(u['email'].strip().lower() == email for u in users):
            raise ValueError("User already exists")
            
        get_hash, _ = get_security_utils()
        
        # Organization Logic: 
        # 1. If org_id is provided, use it (invited user).
        # 2. If no org_id and admin, generate new (pool owner).
        # 3. Else use a global default or none.
        org_id = user_data.get('org_id')
        if not org_id and user_data.get('role') == 'admin':
            org_id = str(uuid.uuid4())

        new_user = {
            "id": str(uuid.uuid4()),
            "email": email,
            "org_id": org_id,
            "password_hash": get_hash(user_data['password']),
            "firstName": user_data.get('firstName', ''),
            "lastName": user_data.get('lastName', ''),
            "role": user_data.get('role', 'viewer'),
            "is_active": True,
            "is_temporary_password": user_data.get('is_temporary_password', False),
            "mfa_enabled": False,
            "mfa_secret": None,
            "created_at": datetime.utcnow().isoformat()
        }
        users.append(new_user)
        
        # MongoDB Primary Sync
        collection = self._get_collection("users")
        if collection is not None:
            try:
                # IMPORTANT: Print to console for user to see in logs
                print(f"DEBUG: Attempting to save user {email} to MongoDB...")
                # We use upsert=True to ensure we don't duplicate on retries
                collection.update_one({'email': email}, {'$set': new_user}, upsert=True)
                logger.info(f"SUCCESS: User {email} successfully persisted to MongoDB.")
                print(f"DEBUG: User {email} saved to MongoDB.")
                # Parallel backup to local mirror
                self._save_users(users)
                return new_user
            except Exception as e:
                print(f"DEBUG: ERROR saving to MongoDB: {e}")
                logger.error(f"CRITICAL: Failed to save user {email} to MongoDB: {e}")
                # Fallback to local mirror to prevent block
                self._save_users(users)
                return new_user
        else:
            print(f"DEBUG: MongoDB NOT configured for user {email}. Saving to local users.json.")
            logger.info(f"MongoDB not configured. Saving user {email} to local storage only.")
            self._save_users(users)
            return new_user

        return new_user

    def verify_user(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        """Verifies credentials with email normalization and Bcrypt hashing."""
        norm_email = email.strip().lower()
        users = self._get_all_users()
        
        _ , verify_pw = get_security_utils()
        
        for user in users:
            if user['email'].strip().lower() == norm_email:
                stored_hash = user.get('password_hash')
                if stored_hash and verify_pw(password, stored_hash):
                    # Return profile without sensitive data
                    profile = user.copy()
                    if 'password_hash' in profile: del profile['password_hash']
                    if 'password' in profile: del profile['password']
                    return profile
                # Legacy check for plain text (if any still exist)
                elif user.get('password') == password:
                    profile = user.copy()
                    if 'password' in profile: del profile['password']
                    return profile
                    
        return None

    def update_user(self, email: str, updates: Dict[str, Any]) -> bool:
        """Updates user fields (role, password, org_id, etc)."""
        norm_email = email.strip().lower()
        users = self._get_all_users()
        found = False
        updated_idx = -1
        
        for i, user in enumerate(users):
            if user['email'].strip().lower() == norm_email:
                if 'password' in updates:
                    get_hash, _ = get_security_utils()
                    updates['password_hash'] = get_hash(updates.pop('password'))
                
                users[i].update(updates)
                users[i]['updated_at'] = datetime.utcnow().isoformat()
                updated_idx = i
                found = True
                break
        
        if found:
            self._save_users(users)
            # Sync to MongoDB if enabled
            collection = self._get_collection("users")
            if collection is not None:
                try:
                    collection.update_one({'email': norm_email}, {'$set': users[updated_idx]}, upsert=True)
                except Exception as e:
                    logger.error(f"MongoDB User Sync Error: {e}")
            return True
        return False

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Retrieves a user by email with normalization."""
        norm_email = email.strip().lower()
        users = self._get_all_users()
        for user in users:
            if user['email'].strip().lower() == norm_email:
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

    def _get_all_integrations(self, owner_email: str) -> Dict[str, Any]:
        collection = self._get_collection("integrations")
        if collection is not None:
            try:
                items = list(collection.find({'owner_email': owner_email}, {'_id': 0}))
                return {item['tool_id'].lower(): item for item in items}
            except Exception: pass

        if os.path.exists(self.local_storage):
            try:
                with open(self.local_storage, 'r') as f:
                    all_integ = json.load(f)
                    return {k.lower(): v for k, v in all_integ.items() if v.get('owner_email') == owner_email}
            except Exception:
                return {}
        return {}

    def _save_integrations(self, integrations: Dict[str, Any]):
        with open(self.local_storage, 'w') as f:
            json.dump(integrations, f, indent=2)

    def _get_local_data(self) -> Dict[str, Any]:
        if os.path.exists(self.local_storage):
            try:
                with open(self.local_storage, 'r') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_local_data(self, data: Dict[str, Any]):
        with open(self.local_storage, 'w') as f:
            json.dump(data, f, indent=2)

    def save_integration(self, tool_id: str, config: Dict[str, Any], owner_email: str, org_id: Optional[str] = None):
        """Saves or updates a tool integration with organization scoping."""
        integrations = self._get_local_data()
        
        # We store integrations by Org (Pool) if available, otherwise by Email
        scope_key = org_id if org_id else owner_email
        if scope_key not in integrations:
            integrations[scope_key] = {}
        
        integrations[scope_key][tool_id] = {
            "config": config,
            "owner_email": owner_email,
            "org_id": org_id,
            "updated_at": datetime.utcnow().isoformat()
        }
        self._save_local_data(integrations)
        
        # MongoDB Primary Sync
        collection = self._get_collection("integrations")
        if collection is not None:
            try:
                collection.update_one(
                    {'org_id': org_id} if org_id else {'owner_email': owner_email},
                    {'$set': {f'tools.{tool_id}': integrations[scope_key][tool_id]}},
                    upsert=True
                )
            except Exception as e:
                logger.error(f"Failed to sync integration to MongoDB: {e}")

    def get_integrations(self, owner_email: str, org_id: Optional[str] = None) -> Dict[str, Any]:
        """Retrieves integrations for the organization (Pool) or individual."""
        # 1. Try MongoDB First
        collection = self._get_collection("integrations")
        if collection is not None:
            try:
                query = {'org_id': org_id} if org_id else {'owner_email': owner_email}
                doc = collection.find_one(query)
                if doc and 'tools' in doc:
                    return doc['tools']
            except Exception: pass
            
        # 2. Fallback to Local
        integrations = self._get_local_data()
        scope_key = org_id if org_id else owner_email
        return integrations.get(scope_key, {})

class WebhookStorage:
    """
    Handles generation and persistence of unique webhook tokens.
    """
    def __init__(self, db_url: Optional[str] = None, base_url: str = "http://localhost:8000"):
        self.db_url = db_url
        self.base_url = base_url.rstrip("/")
        self.db_name = "rca_ai"
        self.local_storage = "webhooks.json"
        self._client = None

    def _get_collection(self, collection_name: str):
        if not self.db_url or not self.db_url.startswith("mongodb"): return None
        if not self._client: self._client = pymongo.MongoClient(self.db_url)
        return self._client.get_database(self.db_name).get_collection(collection_name)

    def _get_local_data(self) -> Dict[str, Any]:
        if os.path.exists(self.local_storage):
            try:
                with open(self.local_storage, 'r') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def generate_token(self, owner_email: str, org_id: Optional[str] = None, name: str = "Inbound Webhook") -> str:
        token = str(uuid.uuid4())
        created_at = datetime.utcnow().isoformat()
        url = f"{self.base_url}/api/alert/{token}"
        mapping = self._get_local_data()
        mapping[token] = {
            "email": owner_email,
            "owner_email": owner_email,  # compatibility
            "org_id": org_id,
            "name": name,
            "created_at": created_at,
            "url": url
        }
        self._save_webhooks(mapping)
        
        # Sync to MongoDB
        collection = self._get_collection("webhooks")
        if collection is not None:
            try:
                collection.insert_one({
                    "token": token,
                    "owner_email": owner_email,
                    "email": owner_email,
                    "org_id": org_id,
                    "name": name,
                    "created_at": created_at,
                    "url": url
                })
            except Exception: pass
            
        return token

    def verify_token(self, token: str) -> Optional[Dict[str, str]]:
        """Returns the owner metadata (email, org_id) if valid."""
        # 1. Try MongoDB
        collection = self._get_collection("webhooks")
        if collection is not None:
            try:
                doc = collection.find_one({"token": token})
                if doc:
                    return {
                        "email": doc.get("owner_email") or doc.get("email"),
                        "org_id": doc.get("org_id"),
                        "name": doc.get("name"),
                        "url": doc.get("url")
                    }
            except Exception: pass
            
        # 2. Local fallback
        mapping = self._get_local_data()
        meta = mapping.get(token)
        if not meta:
            return None
        # normalize older local format
        if "email" not in meta and "owner_email" in meta:
            meta["email"] = meta["owner_email"]
        return meta

    def _save_webhooks(self, webhooks: Dict[str, Any]):
        with open(self.local_storage, 'w') as f:
            json.dump(webhooks, f, indent=2)

    def get_webhooks(self, owner_email: str, org_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns generated webhooks for a user/org scope."""
        results: List[Dict[str, Any]] = []

        # 1. MongoDB first
        collection = self._get_collection("webhooks")
        if collection is not None:
            try:
                query = {"org_id": org_id} if org_id else {"owner_email": owner_email}
                docs = list(collection.find(query, {"_id": 0}))
                for d in docs:
                    token = d.get("token")
                    results.append({
                        "token": token,
                        "name": d.get("name", "Inbound Webhook"),
                        "owner_email": d.get("owner_email") or d.get("email"),
                        "org_id": d.get("org_id"),
                        "created_at": d.get("created_at"),
                        "url": d.get("url") or (f"{self.base_url}/api/alert/{token}" if token else None)
                    })
                if results:
                    return sorted(results, key=lambda x: x.get("created_at") or "", reverse=True)
            except Exception:
                pass

        # 2. Local fallback
        mapping = self._get_local_data()
        for token, meta in mapping.items():
            token_owner = meta.get("owner_email") or meta.get("email")
            token_org = meta.get("org_id")
            if org_id:
                if token_org != org_id:
                    continue
            else:
                if token_owner != owner_email:
                    continue
            results.append({
                "token": token,
                "name": meta.get("name", "Inbound Webhook"),
                "owner_email": token_owner,
                "org_id": token_org,
                "created_at": meta.get("created_at"),
                "url": meta.get("url") or f"{self.base_url}/api/alert/{token}"
            })
        return sorted(results, key=lambda x: x.get("created_at") or "", reverse=True)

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
    def get_api_keys(self, owner_email: str, org_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetches API keys for the whole pool (Org) or individual user."""
        collection = self._get_collection("api_keys")
        if collection is not None:
            try:
                query = {'org_id': org_id} if org_id else {'owner_email': owner_email}
                return list(collection.find(query, {'_id': 0}))
            except Exception: pass
            
        all_keys = self._get_local_data(self.local_keys_storage, {})
        scope_key = org_id if org_id else owner_email
        return all_keys.get(scope_key, [])

    def save_api_key(self, name: str, owner_email: str, org_id: Optional[str] = None) -> str:
        """Saves a new API key scoped to the organization."""
        import secrets
        new_key = f"rca_{secrets.token_hex(24)}"
        key_entry = {
            "id": str(uuid.uuid4()),
            "name": name,
            "key": new_key,
            "owner_email": owner_email,
            "org_id": org_id,
            "created_at": datetime.utcnow().isoformat()
        }
        
        # MongoDB Sync
        collection = self._get_collection("api_keys")
        if collection is not None:
            try:
                collection.insert_one(key_entry.copy())
            except Exception: pass

        all_keys = self._get_local_data(self.local_keys_storage, {})
        scope_key = org_id if org_id else owner_email
        if scope_key not in all_keys:
            all_keys[scope_key] = []
        all_keys[scope_key].append(key_entry)
        self._save_local_data(self.local_keys_storage, all_keys)
        
        return new_key

    def revoke_api_key(self, key_id: str, owner_email: str) -> bool:
        keys = self.get_api_keys(owner_email)
        updated_keys = [k for k in keys if k['id'] != key_id]
        if len(updated_keys) < len(keys):
            # MongoDB Sync
            collection = self._get_collection("api_keys")
            if collection is not None:
                try:
                    collection.delete_one({'id': key_id, 'owner_email': owner_email})
                except Exception: pass

            all_keys = self._get_local_data(self.local_keys_storage, {})
            all_keys[owner_email] = updated_keys
            self._save_local_data(self.local_keys_storage, all_keys)
            return True
        return False

    # Security Settings
    def get_settings(self, owner_email: str, org_id: Optional[str] = None) -> Dict[str, Any]:
        default = {
            "mfa_enabled": False,
            "ip_whitelist_enabled": False,
            "ip_whitelist": "",
            "session_timeout": "8 Hours"
        }
        scope_key = org_id if org_id else owner_email
        collection = self._get_collection("security_settings")
        if collection is not None:
            try:
                query = {'org_id': org_id} if org_id else {'owner_email': owner_email}
                settings = collection.find_one(query, {'_id': 0})
                if settings:
                    return settings
            except Exception: pass
        
        all_set = self._get_local_data(self.local_settings_storage, {})
        return all_set.get(scope_key, default)

    def update_settings(self, new_settings: Dict[str, Any], owner_email: str, org_id: Optional[str] = None) -> Dict[str, Any]:
        current = self.get_settings(owner_email, org_id)
        current.update(new_settings)
        current['owner_email'] = owner_email
        if org_id: current['org_id'] = org_id

        scope_key = org_id if org_id else owner_email
        # MongoDB Primary Sync
        collection = self._get_collection("security_settings")
        if collection is not None:
            try:
                query = {'org_id': org_id} if org_id else {'owner_email': owner_email}
                collection.update_one(query, {'$set': current}, upsert=True)
                # Mirror to local
                all_set = self._get_local_data(self.local_settings_storage, {})
                all_set[scope_key] = current
                self._save_local_data(self.local_settings_storage, all_set)
            except Exception as e:
                logger.error(f"CRITICAL: Failed to save security settings to MongoDB: {e}")
                all_set = self._get_local_data(self.local_settings_storage, {})
                all_set[scope_key] = current
                self._save_local_data(self.local_settings_storage, all_set)
        else:
            all_set = self._get_local_data(self.local_settings_storage, {})
            all_set[scope_key] = current
            self._save_local_data(self.local_settings_storage, all_set)
            
        return current

    # Audit Logs
    def get_audit_logs(self, owner_email: str) -> List[Dict[str, Any]]:
        collection = self._get_collection("audit_logs")
        if collection is not None:
            try:
                return list(collection.find({'owner_email': owner_email}, {'_id': 0}).sort('timestamp', -1).limit(100))
            except Exception: pass
            
        all_logs = self._get_local_data(self.local_logs_storage, [])
        return [l for l in all_logs if l.get('owner_email') == owner_email]

    def add_audit_log(self, event: str, user: str, ip: str, owner_email: str, status: str = "Successful"):
        # MongoDB Sync
        log_entry = {
            "id": str(uuid.uuid4()),
            "owner_email": owner_email,
            "event": event,
            "user": user,
            "ip": ip,
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # MongoDB Primary Sync
        collection = self._get_collection("audit_logs")
        if collection is not None:
            try:
                collection.insert_one(log_entry.copy())
                # Mirror to local
                all_logs = self._get_local_data(self.local_logs_storage, [])
                all_logs.append(log_entry)
                self._save_local_data(self.local_logs_storage, all_logs)
                return log_entry
            except Exception as e:
                logger.error(f"CRITICAL: Failed to save audit log to MongoDB: {e}")
                all_logs = self._get_local_data(self.local_logs_storage, [])
                all_logs.append(log_entry)
                self._save_local_data(self.local_logs_storage, all_logs)
                return log_entry
        else:
            all_logs = self._get_local_data(self.local_logs_storage, [])
            all_logs.append(log_entry)
            self._save_local_data(self.local_logs_storage, all_logs)
            return log_entry

class NotificationStorage(SecurityStorage):
    """
    Manages outgoing notification channels (Email, Teams, Slack).
    """
    def __init__(self, db_url=None):
        super().__init__(db_url)
        # Use a consistent storage location
        self.notification_file = "notifications.json"

    def _get_all_channels(self, owner_email: str, org_id: Optional[str] = None) -> List[Dict[str, Any]]:
        collection = self._get_collection("notifications")
        if collection is not None:
            try:
                query = {'org_id': org_id} if org_id else {'owner_email': owner_email}
                return list(collection.find(query, {'_id': 0}))
            except Exception: pass
        
        all_chan = self._get_local_data(self.notification_file, [])
        if org_id:
            return [c for c in all_chan if c.get('org_id') == org_id]
        return [c for c in all_chan if c.get('owner_email') == owner_email]

    def _save_channels_local(self, channel: Dict[str, Any]):
        all_chan = self._get_local_data(self.notification_file, [])
        # Upsert logic for local file
        found = False
        for i, c in enumerate(all_chan):
            if c['id'] == channel['id']:
                all_chan[i] = channel
                found = True
                break
        if not found:
            all_chan.append(channel)
        self._save_local_data(self.notification_file, all_chan)

    def get_channels(self, owner_email: str, org_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return self._get_all_channels(owner_email, org_id)

    def save_channel(self, channel_data: Dict[str, Any], owner_email: str, org_id: Optional[str] = None) -> Dict[str, Any]:
        channels = self.get_channels(owner_email, org_id)
        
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
                "owner_email": owner_email,
                "org_id": org_id,
                "created_at": datetime.utcnow().isoformat() + "Z",
                "active": True,
                **channel_data
            }
            channel_data = new_channel
        
        # MongoDB Primary Sync
        collection = self._get_collection("notifications")
        if collection is not None:
            try:
                collection.update_one({'id': channel_data['id'], 'owner_email': owner_email}, {'$set': channel_data}, upsert=True)
                # Mirror to local
                self._save_channels_local(channel_data)
                return channel_data
            except Exception as e:
                logger.error(f"CRITICAL: Failed to save notification channel to MongoDB: {e}")
                self._save_channels_local(channel_data)
                return channel_data
        else:
            # Fallback local
            self._save_channels_local(channel_data)
            return channel_data

    def delete_channel(self, channel_id: str, owner_email: str) -> bool:
        channels = self.get_channels(owner_email)
        updated = [c for c in channels if c['id'] != channel_id]
        if len(updated) < len(channels):
            # MongoDB Primary Sync
            collection = self._get_collection("notifications")
            if collection is not None:
                try:
                    collection.delete_one({'id': channel_id, 'owner_email': owner_email})
                    # Mirror delete to local if it exists
                    all_chan = self._get_local_data(self.notification_file, [])
                    updated_local = [c for c in all_chan if c['id'] != channel_id]
                    self._save_local_data(self.notification_file, updated_local)
                    return True
                except Exception as e:
                    logger.error(f"CRITICAL: Failed to delete channel from MongoDB: {e}")
                    return True
            else:
                # Local only fallback
                all_chan = self._get_local_data(self.notification_file, [])
                updated_local = [c for c in all_chan if c['id'] != channel_id]
                self._save_local_data(self.notification_file, updated_local)
                return True
        return False

    def toggle_channel(self, channel_id: str, active: bool, owner_email: str) -> bool:
        channels = self.get_channels(owner_email)
        found = False
        for c in channels:
            if c['id'] == channel_id:
                c['active'] = active
                found = True
                break
                
        # MongoDB Primary Sync
        collection = self._get_collection("notifications")
        if collection is not None:
            try:
                collection.update_one({'id': channel_id, 'owner_email': owner_email}, {'$set': {'active': active}})
                # Update local if it exists
                all_chan = self._get_local_data(self.notification_file, [])
                for i, c in enumerate(all_chan):
                    if c['id'] == channel_id:
                        all_chan[i]['active'] = active
                        break
                self._save_local_data(self.notification_file, all_chan)
                return True
            except Exception as e:
                logger.error(f"CRITICAL: Failed to toggle channel in MongoDB: {e}")
                return True
        else:
            # Local only
            all_chan = self._get_local_data(self.notification_file, [])
            for i, c in enumerate(all_chan):
                if c['id'] == channel_id:
                    all_chan[i]['active'] = active
                    break
            self._save_local_data(self.notification_file, all_chan)
            return True
        return found
