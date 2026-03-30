# RCA Platform - Frontend

The frontend of the Root Cause Detector is a high-performance, real-time observability dashboard built with **React**, **Vite**, and **Vanilla CSS**. It provides a premium, AI-driven experience for SREs and DevOps engineers to monitor system health and visualize automated RCA reports.

---

## Architecture & Component Breakdown

The application follows a modular, component-based architecture located in `src/components/`.

### 1. AI Dashboard (`Dashboard.jsx`)
*   **Role**: The primary view for real-time system monitoring.
*   **Key Features**:
    *   **Live Incident Stream**: Displays incoming alerts with real-time status updates.
    *   **Severity Trends**: Sparkline visualizations for Critical, High, and Moderate incidents.
    *   **Time Filtering**: Supports 24h, 7d, and month-level data aggregation.
    *   **Search**: Intelligent filtering of incidents based on service name or alert type.

### 2. Incident Manager (`IncidentManager.jsx`)
*   **Role**: Dedicated view for triaging and managing the lifecycle of alerts.
*   **Capabilities**:
    *   **Status Toggling**: Acknowledge or Resolve incidents directly from the UI.
    *   **Priority Filtering**: Filter by Critical, High, or Low priority alerts.

### 3. Reports Manager (`ReportsManager.jsx`)
*   **Role**: A structured archive of all historical Root Cause Analysis reports.
*   **Capabilities**:
    *   **Deep Linking**: Integration with the Dashboard to jump directly to an AI-generated RCA.
    *   **Multi-Agent Detail**: Displays the full reasoning from the AI Crew (Planner, Log Agent, etc.).

### 4. System Settings & Wizard (`SystemSettings.jsx`)
*   **Role**: The administrative hub for platform configuration.
*   **Key Features**:
    *   **Integration Wizard**: Step-by-step connection for AWS, New Relic, and Datadog.
    *   **Webhook Management**: Dynamic generation of custom webhook endpoints.
    *   **Security Center**: API Key management and MFA configuration.
    *   **Notification Channels**: Configuration for Slack, Teams, and Email alerts.

---

## Getting Started

### 1. Prerequisite
Ensure you have **Node.js 20+** installed.

### 2. Installation
Install project dependencies:
```bash
npm install
```

### 3. Environment Configuration
Create a `.env` file in the `frontend/` directory:
```env
VITE_BACKEND_URL=http://localhost:8000
```

### 4. Development Server
Start the Vite development server:
```bash
npm run dev
```

---

## Production & Deployment

The frontend is designed to be served by **Nginx** for optimal performance and SPA routing support.

### **Dockerized Deployment**
Build and run the frontend container:
```bash
# Build the image
docker build -t rca-frontend .

# Run the container
docker run -p 80:80 rca-frontend
```

### **Nginx Configuration (`nginx.conf`)**
Our custom Nginx configuration includes:
*   **SPA Routing**: Uses `try_files $uri $uri/ /index.html` to ensure React Router paths (e.g., `/dashboard`) don't return 404 on refresh.
*   **Security Headers**: Pre-configured for standard production environments.

---

## 🛠️ Tech Stack
*   **Framework**: [React 19](https://react.dev/)
*   **Build Tool**: [Vite 8](https://vitejs.dev/)
*   **Icons**: [Lucide React](https://lucide.dev/)
*   **State Management**: React Hooks (useState, useEffect)
*   **PDF Generation**: [jsPDF](https://github.com/parallax/jsPDF) (for report exports)
*   **Auth**: Firebase (Google Auth support)
