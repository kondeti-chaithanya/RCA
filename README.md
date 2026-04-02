# ROOT-CAUSE-DETECTOR: AIOps Investigation Platform

A production-grade, AI-driven **Root Cause Analysis (RCA)** engine that automates the entire lifecycle of incident management—from alert ingestion to deep-dive forensic investigation.

---

## System Architecture


The platform bridges modern observability tools with a **Multi-Agent Orchestrator** to provide human-readable diagnoses for complex system failures.

```mermaid
graph TD
    subgraph Ingestion
        A[External Alerts] -->|Webhook/API| B[FastAPI Endpoint]
    end

    subgraph Orchestration
        B --> C[InvestigationOrchestrator]
        C --> D[CrewAI DebuggerCrew]
    end

    subgraph "AI Investigation Crew"
        D --> E1[Planner Agent]
        E1 --> E2[Metrics Agent]
        E1 --> E3[Logs Agent]
        E1 --> E4[Trace Agent]
        E1 --> E5[K8s Agent]
        E2 & E3 & E4 & E5 --> F[Root Cause Agent]
    end

    subgraph Persistence
        F --> G[Incident Storage]
        G --> H[(JSON / MongoDB)]
    end

    subgraph UI
        H --> I[React Dashboard]
        I --> J[Incident Stream]
        I --> K[Severity Trends]
        I --> L[Bulk Admin Actions]
    end
```

---

## The AI Crew (8 Specialized Agents)

Our **DebuggerCrew** leverages a collective of LLM-powered agents, each with a specific domain of expertise:

1.  **QuestionAnalyzer**: Deconstructs incoming raw alert JSON into structured investigation tasks.
2.  **PlannerAgent**: Architects the optimal debugging strategy based on the alert type (e.g., latency vs. resource exhaustion).
3.  **MetricsAgent**: Queries **Prometheus** and **New Relic** to identify performance anomalies.
4.  **LogAgent**: performs intelligent pattern matching and stack trace extraction from application logs.
5.  **TraceAgent**: Interrogates **Jaeger** or **New Relic** distributed traces to find cross-service bottlenecks.
6.  **KubernetesAgent**: Inspects pod status, events, and resource limits within the cluster.
7.  **CodeAgent**: Navigates the source repository to identify the specific file and line number causing the issue.
8.  **RootCauseAgent**: Synthesizes all evidence into a definitive RCA report with actionable solutions.

---

##  Key Features

### Modern Dashboard
-   **Real-time Investigation Stream**: Chronological feed of active AI investigations.
-   **Severity Trend Tracking**: Premium sparklines visualizing Critical, High, Moderate, and Low incident trends.
-   **Granular Filtering**: Instantly zoom into the "Last Hour", "Last 24h", or "Past Week".
-   **Global Search**: Filter incidents by Alert Name, Service ID, or Incident ID.

### Admin & Ops Tools
-   **Bulk Resolution**: One-click "Resolve All" to clear the investigation stream.
-   **PDF Performance Reports**: Generate professional AI-driven summary reports for stakeholders.
-   **Integration Wizard**: Connect AWS, New Relic, Datadog, and Prometheus in seconds.
-   **Webhook Center**: Generate unique secure endpoints for any custom monitoring tool.

### Security & Scaling
-   **Multi-Factor Authentication (MFA)**: Secure access via Google Authenticator / TOTP.
-   **Social Login**: Seamless Google-powered authentication.
-   **Audit Logging**: Comprehensive tracking of all administrative actions (logins, resolutions, etc.).
-   **Multi-Storage Support**: Switch between **Local JSON** for dev or **MongoDB / PostgreSQL** for production.

---

## Getting Started

### Backend Setup
1. `cd backend`
2. `pip install -r requirements.txt`
3. `python api.py` (Runs on port 8000)

### Frontend Setup
1. `cd frontend`
2. `npm install`
3. `npm run dev` (Runs on port 5173)

---

## Repository Structure
```bash
├── backend/
│   ├── agents/          # AI Agent definitions
│   ├── tools/           # Custom tools (Prometheus, K8s, grep, etc.)
│   ├── utils/           # Storage, Notifiers, and Configurations
│   ├── api.py           # FastAPI Main application
│   └── crew.py          # CrewAI instance logic
└── frontend/
    ├── src/
    │   ├── components/  # React UI Components
    │   ├── assets/      # Styles and Graphics
    └── App.jsx          # Main routing & state
```

---

