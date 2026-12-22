# Autonomous Internet Outage Survival and Network Intelligence Simulator

A full-stack network resilience application for monitoring real network connectivity, running virtual outage simulations, testing recovery status, managing offline tasks, analyzing network behavior, viewing topology, and exporting reports.

## 1. What the Application Provides

- Real Network Mode for DNS, TCP, gateway, interface, and connection measurements.
- Simulation Mode for virtual outage and degradation scenarios.
- Start, pause, resume, and stop controls for simulations.
- SQLite persistence for metrics, outages, tasks, recovery logs, events, and AI analysis.
- Offline task creation and pending-operation synchronization.
- Live Web-based dashboard with charts, topology, event history, analytics, and CSV export.
- Clear labels that distinguish measured real data from simulated data.

The simulator never changes Windows network settings or intentionally disconnects the real internet connection.

## 2. Prerequisites

Install these applications before setup:

| Software | Recommended version | Purpose |
|---|---:|---|
| Python | 3.14 or newer | FastAPI backend |
| Node.js | 20 or newer | React and Vite frontend |
| npm | Included with Node.js | Frontend dependency manager |
| Modern browser | Chrome, Edge, or Firefox | Dashboard |
| Git | Optional | Download and version control |

Verify installations:

```powershell
python --version
node --version
npm --version
```

If `python` is not recognized, reopen the terminal after installing Python and enable the Python launcher or add Python to `PATH`.

## 3. Project Location

The default project directory is:

```text
W:\autonomous-network-survival
```

It contains:

```text
autonomous-network-survival\
  backend\
    app\
      main.py
    requirements.txt
  frontend\
    src\
    package.json
  data\
  reports\
  .env.example
  .gitignore
  README.md
```

## 4. Complete Setup

Open PowerShell and change to the project directory:

```powershell
cd W:\autonomous-network-survival
```

### 4.1 Create the Python Virtual Environment

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

When activated, the terminal prompt should begin with `(.venv)`.

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

This changes the policy only for the current terminal process.

### 4.2 Install Backend Packages

```powershell
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
```

Backend packages include FastAPI, Uvicorn, SQLAlchemy, NumPy, Pandas, Scikit-learn, NetworkX, and psutil.

### 4.3 Install Frontend Packages

Open a second PowerShell window:

```powershell
cd W:\autonomous-network-survival\frontend
npm install
```

This creates `frontend\node_modules`.

### 4.4 Environment Configuration

The backend currently uses a local SQLite database at:

```text
W:\autonomous-network-survival\data\network.db
```

The optional settings template is `.env.example`:

```text
APP_NAME=Autonomous Network Survival
DATABASE_URL=sqlite:///./data/network.db
MONITOR_INTERVAL_SECONDS=5
CORS_ORIGINS=http://localhost:5173
```

No environment variables are required for basic local setup. Create `.env` only if you intentionally add environment loading to the backend.

## 5. Running the Application

Two terminals must remain running.

### 5.1 Terminal 1: Start the Backend

```powershell
cd W:\autonomous-network-survival
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend addresses:

- API root: `http://127.0.0.1:8000`
- Health endpoint: `http://127.0.0.1:8000/api/health`
- Interactive API documentation: `http://127.0.0.1:8000/docs`
- WebSocket: `ws://127.0.0.1:8000/ws`

Leave this terminal open.

### 5.2 Terminal 2: Start the Frontend

```powershell
cd W:\autonomous-network-survival\frontend
npm run dev
```

Open the URL printed by Vite, normally:

```text
http://localhost:5173
```

Leave this terminal open while using the dashboard.

To stop either process, press `Ctrl+C` in its terminal.

## 6. Using Real Network Mode

Real Network Mode is measured by the backend.

It performs:

- DNS resolution of a public hostname.
- TCP connectivity checks to `1.1.1.1:443`.
- Latency measurements from successful TCP probes.
- Packet-loss percentage from failed TCP probes.
- Jitter from variation between successful probe timings.
- Gateway reachability checks by pinging a derived local gateway address.
- Active network interface discovery through psutil.

Open **Settings**, then select **Real Network**.

Real mode labels are:

- `REAL`
- `Measured real network`
- `LIVE REAL DATA`

Measurement limitations:

- Corporate firewalls or restrictive networks may block TCP or ICMP probes.
- Ping availability depends on Windows permissions and firewall rules.
- Packet loss is estimated from repeated probes; it is not a full packet-capture measurement.
- Packet contents and sensitive traffic are not collected.

## 7. Using Simulation Mode

Simulation Mode must be used for controlled outage demonstrations.

Open **Settings**, select **Simulation**, then open **Outage Simulator**.

Available scenarios:

1. Complete Internet Outage
2. High Latency
3. Packet Loss
4. DNS Server Failure
5. Gateway Failure
6. Intermittent Connectivity
7. Slow Network
8. Primary Network Failure
9. Multiple Failures

For each scenario:

1. Select a scenario card.
2. Click **Start**.
3. Use **Pause** to freeze that simulation state.
4. Use **Resume** to continue.
5. Use **Stop** to stop the virtual scenario and restore Real Network mode.

Simulation labels are:

- `SIMULATION`
- `Virtual simulation`
- `SIMULATED DATA`

The frontend and backend do not modify real network settings during simulation.

## 8. Offline Tasks and Synchronization

Open **Offline Survival**:

1. Enter a task title.
2. Enter an optional description.
3. Click **Add Task**.
4. Tasks are stored in SQLite with a unique operation ID.
5. Pending tasks remain available after dashboard or backend restarts.
6. Click **Synchronize** after connectivity is available.

Synchronization is retry-safe by operation ID, which prevents duplicate synchronization of the same task.

## 9. AI Analysis and Reports

Open **AI Intelligence** to view:

- Isolation Forest anomaly analysis.
- Rule-based degradation prediction.
- Transparent recommendations.
- Analysis mode and uncertainty labels.

AI outputs are indicators, not guaranteed outage forecasts.

Open **Analytics & Reports** to:

- View uptime and latency summaries.
- View outage duration and recovery metrics.
- Download the network metrics CSV report.

The report download endpoint is:

```text
http://127.0.0.1:8000/api/reports/export
```

## 10. Database and Generated Files

SQLite database:

```text
W:\autonomous-network-survival\data\network.db
```

The database is created automatically on first backend startup.

Data is persisted for:

- Network metrics
- Outage events
- Network interfaces
- Recovery logs
- Offline tasks
- System events
- AI analysis

Do not delete `network.db` while the backend is running.

## 11. API Testing

Check backend health:

```powershell
curl.exe -s http://127.0.0.1:8000/api/health
```

Check real or simulation status:

```powershell
curl.exe -s http://127.0.0.1:8000/api/network/status
```

Switch to simulation mode:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/network/mode `
  -H "Content-Type: application/json" `
  -d '{\"mode\":\"simulation\"}'
```

Switch to real mode:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/network/mode `
  -H "Content-Type: application/json" `
  -d '{\"mode\":\"real\"}'
```

Start a complete outage:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/simulation/start `
  -H "Content-Type: application/json" `
  -d '{\"scenario\":\"complete_outage\",\"interval_seconds\":5}'
```

Stop the simulation:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/simulation/stop
```

## 12. Frontend Validation

Run tests:

```powershell
cd W:\autonomous-network-survival\frontend
npm test
```

Run the production build:

```powershell
npm run build
```

Preview the production build:

```powershell
npm run preview
```

Check frontend linting:

```powershell
npm run lint
```

The production build output is stored in:

```text
frontend\dist\
```

## 13. Troubleshooting

### Port 8000 is already in use

Change the backend port:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8001
```

Then change the frontend API base URL in `frontend\src\App.jsx` from port `8000` to `8001`.

### Port 5173 is already in use

Run Vite on another port:

```powershell
npm run dev -- --port 5174
```

### Frontend cannot reach the backend

Confirm:

1. The backend terminal is running.
2. `http://127.0.0.1:8000/api/health` opens successfully.
3. The frontend API URL in `App.jsx` uses port `8000`.
4. Browser network blocking or firewall restrictions are not enabled.

### PowerShell activation is blocked

Use the process-only execution policy:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### npm installation fails

Try:

```powershell
node --version
npm --version
npm cache verify
npm install
```

### Python package installation fails

Use Python 3.14 or a supported 64-bit Python version, then recreate the environment:

```powershell
cd W:\autonomous-network-survival
Remove-Item -Recurse -Force .venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
```

Do not delete `.venv` while it is active or while a Python process is using it.

## 14. Quick Start Summary

Terminal 1:

```powershell
cd W:\autonomous-network-survival
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
cd W:\autonomous-network-survival\frontend
npm install
npm run dev
```

Open `http://localhost:5173`.
