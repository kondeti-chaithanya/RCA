# 🧠 RCA Engine Backend

This directory houses the intelligence and orchestration core of the **Root Cause Analyzer (RCA)** platform. It uses a multi-agent architectural pattern powered by **FastAPI** and **CrewAI**.

## 🚀 Quick Start

### 1. Prerequisite Setup
Ensure you have Python 3.9+ and a virtual environment activated:
```bash
# Setup Venv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

```

### 2. Launch the Engine
```bash
python3 api.py
```
By default, the API will be available at `http://localhost:8000`.

---

## 🏗️ Core Architecture & Data Flow

### 1. The Orchestration Layer
This layer handles the outside world and coordinates internal components.

#### `api.py` (The Gateway)
*   **Role**: Exposes the FastAPI web server. Handles all REST requests from the UI and incoming Webhooks from monitoring tools.
*   **Database Usage**: 
    *   Calls `orchestrator.users` to verify logins.
    *   Calls `orchestrator.webhooks` to verify incoming alert tokens.
    *   Calls `orchestrator.storage` to fetch stats for the dashboard.

#### `orchestrator.py` (The Conductor)
*   **Role**: The "Command & Control" center. It takes an alert, fetches the right tool configurations, and initializes the AI Crew.
*   **Database Usage**:
    *   **Reads** from `integrations.json` (via `IntegrationStorage`) to inject API keys into the AI agents before they start investigating.
    *   **Writes** the final investigation status to `incidents.json`.

---

## 🤖 2. The AI Reasoning Layer
This is where the actual "Thinking" happens using CrewAI.

#### `crew.py` (The Brain)
*   **Role**: Defines the `DebuggerCrew`. It sets up the hierarchy of agents and assigns them specific tasks.
*   **Database Usage**: Consumes the `config.yaml` and dynamic integration configs to "arm" its agents with tools.

#### `agents/` (The Specialized Experts)
*   **`log_agent.py`**: Reads raw log files or CloudWatch streams to find stack traces.
*   **`observability_agents.py`**: Focuses on Prometheus and Kubernetes metrics.
*   **`root_cause_agent.py`**: The "finisher." It takes all evidence and writes the final summary.

---

## 🛠️ 3. The Tooling Layer (`/tools`)
These are the "Hands" of the AI agents.

#### `enterprise_tools.py`
*   **Role**: Contains adapters for New Relic, AWS, and Datadog.
*   **Logic**: Contains functions like `fetch_metrics` and `query_logs` that agents call.

---

## 💾 4. Persistence Layer (Production-Grade Storage)
The platform features a **Hybrid Storage Strategy** for development and production:
1.  **Local Mode (Default)**: Uses JSON files in the `backend/` root (e.g., `incidents.json`).
2.  **Production Mode (MongoDB)**: When a `database.url` is provided in `config.yaml`, the system automatically shifts all persistence to a MongoDB cluster.

### 🔄 Migrating to MongoDB
If you are moving from local JSON files to MongoDB Atlas, run the provided migration utility:
```bash
cd backend
python3 scripts/migrate_to_mongo.py
```
This will automatically sync your existing incidents, user profiles, and integrations to your cloud cluster.

| File | MongoDB Collection | Purpose |
| :--- | :--- | :--- |
| **`incidents.json`** | `IncidentStorage` | Stores every RCA result, confidence scores, and raw alert payloads. |
| **`users.json`** | `UserStorage` | Stores hashed IDs, roles (Admin/Viewer), and MFA secrets. |
| **`integrations.json`** | `IntegrationStorage` | Encrypted-ready storage for your New Relic/AWS API keys. |
| **`webhooks.json`** | `WebhookStorage` | Registry of all active webhook URLs and their security tokens. |
| **`audit_logs.json`** | `SecurityStorage` | Immutable log of "Who did what" (e.g., "Admin deleted an API key"). |
| **`api_keys.json`** | `SecurityStorage` | Stores the `rca_...` tokens used for programmatic access. |
| **`security_settings.json`** | `SecurityStorage` | Global flags for MFA and IP Whitelisting. |

---

## ⚙️ 5. Configuration
*   **`config.yaml`**: The static "Boot" configuration (default model names, default paths).
*   **`config.py`**: Uses **Pydantic** to validate that your settings are correct before the engine starts. It merges the static YAML with dynamic environment variables.
