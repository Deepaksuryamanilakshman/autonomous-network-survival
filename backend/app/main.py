import asyncio
import csv
import io
import random
import socket
import sys
import threading
import time
import uuid
import subprocess
import statistics
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

import psutil
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, Float, Integer, String, Text, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = f"sqlite:///{(DATA_DIR / 'network.db').as_posix()}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class NetworkMetric(Base):
    __tablename__ = "network_metrics"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    latency = Column(Float, default=0)
    packet_loss = Column(Float, default=0)
    jitter = Column(Float, default=0)
    dns_response = Column(Float, default=0)
    connection_status = Column(String, default="offline")
    monitoring_mode = Column(String, default="real")


class OutageEvent(Base):
    __tablename__ = "outage_events"
    id = Column(Integer, primary_key=True)
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)
    outage_type = Column(String, default="unknown")
    severity = Column(String, default="warning")
    duration = Column(Float, default=0)
    recovery_status = Column(String, default="pending")


class NetworkInterface(Base):
    __tablename__ = "network_interfaces"
    id = Column(Integer, primary_key=True)
    interface_name = Column(String)
    interface_type = Column(String)
    interface_status = Column(String)
    is_primary = Column(Integer, default=0)
    is_backup = Column(Integer, default=0)


class RecoveryLog(Base):
    __tablename__ = "recovery_logs"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    failure_type = Column(String)
    selected_interface = Column(String)
    recovery_action = Column(Text)
    recovery_result = Column(String)


class OfflineTask(Base):
    __tablename__ = "offline_tasks"
    id = Column(Integer, primary_key=True)
    task_title = Column(String)
    task_description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    sync_status = Column(String, default="pending")
    operation_id = Column(String, unique=True)


class SystemEvent(Base):
    __tablename__ = "system_events"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    event_type = Column(String)
    severity = Column(String)
    description = Column(Text)


class AIAnalysis(Base):
    __tablename__ = "ai_analysis"
    id = Column(Integer, primary_key=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    anomaly_score = Column(Float)
    prediction = Column(Text)
    recommendation = Column(Text)
    analysis_mode = Column(String)


Base.metadata.create_all(engine)


class TaskInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)


class SimulationInput(BaseModel):
    scenario: str = Field(pattern="^(complete_outage|high_latency|packet_loss|dns_failure|gateway_failure|intermittent|slow_network|primary_failure|multiple_failures)$")
    interval_seconds: int = Field(default=5, ge=1, le=60)


class ModeInput(BaseModel):
    mode: str = Field(pattern="^(real|simulation)$")


class ConnectionManager:
    def __init__(self):
        self.connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.connections:
            self.connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in list(self.connections):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(connection)


manager = ConnectionManager()

simulation = {
    "state": "stopped",
    "scenario": None,
    "interval": 5,
    "started_at": None,
}

monitoring = {
    "mode": "real",
    "status": "online",
}


def add_event(session: Session, event_type: str, severity: str, description: str):
    session.add(SystemEvent(event_type=event_type, severity=severity, description=description))
    session.commit()


def dns_check(host: str = "example.com") -> float:
    started = time.perf_counter()
    try:
        socket.getaddrinfo(host, 443, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror:
        return -1
    return round((time.perf_counter() - started) * 1000, 2)


def real_network_check() -> dict:
    dns_ms = dns_check()
    tcp_samples = []
    for _ in range(4):
        started = time.perf_counter()
        try:
            with socket.create_connection(("1.1.1.1", 443), timeout=1.5):
                tcp_samples.append((time.perf_counter() - started) * 1000)
        except OSError:
            pass

    packet_loss = ((4 - len(tcp_samples)) / 4) * 100
    latency = statistics.mean(tcp_samples) if tcp_samples else 0
    jitter = statistics.pstdev(tcp_samples) if len(tcp_samples) > 1 else 0

    gateway_available = False
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("1.1.1.1", 80))
        local_ip = probe.getsockname()[0]
        probe.close()
        gateway_ip = ".".join(local_ip.split(".")[:3] + ["1"])
        if sys.platform.startswith("win"):
            gateway_probe = subprocess.run(
                ["ping.exe", "-n", "1", "-w", "800", gateway_ip],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
        else:
            gateway_probe = subprocess.run(
                ["ping", "-c", "1", "-W", "1", gateway_ip],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
        gateway_available = gateway_probe.returncode == 0
    except (OSError, subprocess.SubprocessError):
        gateway_available = False

    if dns_ms < 0 and not tcp_samples:
        status = "offline"
        failure_category = "dns_and_internet_failure"
    elif not tcp_samples or not gateway_available:
        status = "offline"
        failure_category = "gateway_or_internet_failure"
    elif dns_ms < 0:
        status = "unstable"
        failure_category = "dns_failure"
    elif latency > 80 or packet_loss > 3 or jitter > 20:
        status = "unstable"
        failure_category = "degraded_connectivity"
    else:
        status = "online"
        failure_category = "none"
    return {
        "latency": round(latency, 2),
        "packet_loss": round(packet_loss, 2),
        "jitter": round(jitter, 2),
        "dns_response": round(dns_ms if dns_ms >= 0 else 0, 2),
        "connection_status": status,
        "monitoring_mode": "real",
        "failure_category": failure_category,
        "gateway_available": gateway_available,
    }


def simulated_network_check() -> dict:
    scenario = simulation["scenario"]
    base = {
        "complete_outage": (0, 100, 35, 0, "offline"),
        "high_latency": (420, 2.5, 85, 8, "unstable"),
        "packet_loss": (75, 18, 24, 12, "unstable"),
        "dns_failure": (35, 1.2, 10, -1, "offline"),
        "gateway_failure": (0, 100, 28, 0, "offline"),
        "intermittent": (random.choice([25, 240, 0]), random.choice([1, 22, 100]), random.choice([5, 60, 30]), random.choice([6, -1]), "unstable"),
        "slow_network": (680, 8, 120, 28, "unstable"),
        "primary_failure": (0, 100, 25, 0, "offline"),
        "multiple_failures": (0, 100, 30, -1, "offline"),
    }.get(scenario, (35, 1, 6, 8, "online"))
    latency, loss, jitter, dns, status = base
    return {
        "latency": round(max(0, latency + random.uniform(-5, 5)), 2),
        "packet_loss": round(min(100, loss + random.uniform(-2, 2)), 2),
        "jitter": round(max(0, jitter + random.uniform(-3, 3)), 2),
        "dns_response": 0 if dns < 0 else round(dns + random.uniform(-1, 2), 2),
        "connection_status": status,
        "monitoring_mode": "simulation",
    }


def interface_inventory() -> list:
    stats = psutil.net_if_stats()
    excluded_primary_terms = ("loopback", "vpn", "virtual", "local area connection*")
    primary_name = next(
        (
            name for name, details in stats.items()
            if details.isup and not any(term in name.lower() for term in excluded_primary_terms)
        ),
        None,
    )
    if primary_name is None:
        primary_name = next((name for name, details in stats.items() if details.isup), next(iter(stats), None))

    result = []
    for name, details in stats.items():
        lowered_name = name.lower()
        if "loopback" in lowered_name:
            interface_type = "Loopback"
        elif "wi-fi" in lowered_name or "wireless" in lowered_name:
            interface_type = "Wi-Fi"
        elif "bluetooth" in lowered_name:
            interface_type = "Bluetooth"
        elif "vpn" in lowered_name:
            interface_type = "VPN"
        elif "virtual" in lowered_name or "local area connection*" in lowered_name:
            interface_type = "Virtual"
        else:
            interface_type = "Ethernet"
        result.append({
            "interface_name": name,
            "interface_type": interface_type,
            "interface_status": "available" if details.isup else "down",
            "is_primary": name == primary_name,
            "is_backup": name != primary_name and details.isup and interface_type not in {"Loopback", "Virtual", "VPN"},
        })
    if not result:
        result.append({"interface_name": "Virtual Interface", "interface_type": "Ethernet", "interface_status": "available", "is_primary": 1, "is_backup": 0})
    return result


def health_score(latency: float, packet_loss: float, jitter: float, status: str) -> int:
    if status == "offline":
        return 8
    latency_score = max(0, 100 - max(0, latency - 20) * 0.35)
    loss_score = max(0, 100 - packet_loss * 5)
    jitter_score = max(0, 100 - jitter * 2)
    score = latency_score * 0.45 + loss_score * 0.35 + jitter_score * 0.20
    return int(max(0, min(100, score)))


async def monitor_loop():
    while True:
        try:
            with SessionLocal() as session:
                if monitoring["mode"] == "simulation":
                    metrics = simulated_network_check() if simulation["state"] == "running" else {
                        "latency": 0,
                        "packet_loss": 0,
                        "jitter": 0,
                        "dns_response": 0,
                        "connection_status": "unstable",
                        "monitoring_mode": "simulation",
                    }
                else:
                    metrics = real_network_check()
                metric_payload = {key: value for key, value in metrics.items() if key in {
                    "latency", "packet_loss", "jitter", "dns_response", "connection_status", "monitoring_mode"
                }}
                row = NetworkMetric(**metric_payload)
                session.add(row)
                session.commit()
                latest = {
                    "id": row.id,
                    "timestamp": row.timestamp.isoformat() + "Z",
                    **metrics,
                    "health_score": health_score(row.latency, row.packet_loss, row.jitter, row.connection_status),
                }
                await manager.broadcast({"type": "network_metrics", "data": latest})

                if row.connection_status != "online":
                    open_outage = session.query(OutageEvent).filter(OutageEvent.end_time.is_(None)).first()
                    if not open_outage:
                        session.add(OutageEvent(outage_type="connectivity_failure", severity="critical" if row.connection_status == "offline" else "warning"))
                        add_event(session, "network_outage", "critical", f"Network entered {row.connection_status} state")
                else:
                    open_outages = session.query(OutageEvent).filter(OutageEvent.end_time.is_(None)).all()
                    for outage in open_outages:
                        outage.end_time = datetime.utcnow()
                        outage.duration = (outage.end_time - outage.start_time).total_seconds()
                        outage.recovery_status = "restored"
                    session.commit()
        except Exception as exc:
            print(f"Monitor loop error: {exc}")
        await asyncio.sleep(simulation["interval"] if monitoring["mode"] == "simulation" else 5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(monitor_loop())
    yield
    task.cancel()


app = FastAPI(title="Autonomous Internet Outage Survival API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return {"status": "healthy", "service": "network-intelligence", "timestamp": datetime.utcnow().isoformat()}


@app.get("/api/network/status")
def network_status():
    with SessionLocal() as session:
        row = session.query(NetworkMetric).order_by(NetworkMetric.id.desc()).first()
        if not row:
            measured = real_network_check()
            row = NetworkMetric(**{key: value for key, value in measured.items() if key in {
                "latency", "packet_loss", "jitter", "dns_response", "connection_status", "monitoring_mode"
            }})
            session.add(row)
            session.commit()
        interfaces = interface_inventory()
        for item in interfaces:
            existing = session.query(NetworkInterface).filter_by(interface_name=item["interface_name"]).first()
            if existing:
                existing.interface_status = item["interface_status"]
                existing.is_primary = item["is_primary"]
                existing.is_backup = item["is_backup"]
            else:
                session.add(NetworkInterface(**item))
        session.commit()
        measured = real_network_check() if monitoring["mode"] == "real" else (
            simulated_network_check() if simulation["state"] == "running" else {
                "latency": row.latency,
                "packet_loss": row.packet_loss,
                "jitter": row.jitter,
                "dns_response": row.dns_response,
                "connection_status": "unstable",
                "monitoring_mode": "simulation",
                "failure_category": "paused",
                "gateway_available": False,
            }
        )
        return {
            "mode": monitoring["mode"],
            "status": measured["connection_status"],
            "latency": measured["latency"],
            "packet_loss": measured["packet_loss"],
            "jitter": measured["jitter"],
            "dns_response": measured["dns_response"],
            "failure_category": measured.get("failure_category", "simulated" if monitoring["mode"] == "simulation" else "none"),
            "gateway_available": measured.get("gateway_available", True),
            "health_score": health_score(measured["latency"], measured["packet_loss"], measured["jitter"], measured["connection_status"]),
            "simulation": simulation,
        }


@app.get("/api/network/metrics")
def network_metrics(limit: int = 40):
    limit = min(max(limit, 1), 200)
    with SessionLocal() as session:
        rows = session.query(NetworkMetric).order_by(NetworkMetric.id.desc()).limit(limit).all()
        return [{"id": r.id, "timestamp": r.timestamp.isoformat() + "Z", "latency": r.latency, "packet_loss": r.packet_loss, "jitter": r.jitter, "dns_response": r.dns_response, "connection_status": r.connection_status, "monitoring_mode": r.monitoring_mode} for r in reversed(rows)]


@app.get("/api/network/interfaces")
def network_interfaces():
    return {"interfaces": interface_inventory()}


@app.get("/api/network/topology")
def topology():
    status = network_status()
    interfaces = interface_inventory()
    primary = next((item for item in interfaces if item["is_primary"]), interfaces[0])
    backup_available = any(item["is_backup"] and item["interface_status"] == "available" for item in interfaces)
    scenario = simulation["scenario"] if monitoring["mode"] == "simulation" else None

    interface_status = "active" if primary["interface_status"] == "available" else "failed"
    router_status = interface_status
    gateway_status = "failed" if scenario == "gateway_failure" else "active"
    dns_status = "failed" if scenario == "dns_failure" else "active"
    internet_status = "failed" if scenario in {"complete_outage", "gateway_failure", "multiple_failures", "primary_failure"} else (
        "degraded" if status["status"] == "unstable" else "active" if status["status"] == "online" else "failed"
    )

    if monitoring["mode"] == "real":
        gateway_status = "active" if status["gateway_available"] else "failed"
        dns_status = "active" if status["dns_response"] > 0 else "failed"
        internet_status = "active" if status["status"] == "online" else "degraded" if status["status"] == "unstable" else "failed"

    if scenario == "primary_failure":
        interface_status = "failed"
        router_status = "failed"
    elif scenario == "complete_outage":
        internet_status = "failed"
    elif scenario == "multiple_failures":
        gateway_status = "failed"
        dns_status = "failed"
        internet_status = "failed"

    cloud_status = internet_status
    backup_status = "standby" if backup_available else "unavailable"
    if scenario == "primary_failure" and backup_available:
        backup_status = "active"

    nodes = [
        {"id": "device", "label": "User Device", "kind": "device", "status": "active", "detail": "Monitoring host", "x": 50, "y": 8},
        {"id": "interface", "label": primary["interface_name"], "kind": "interface", "status": interface_status, "detail": f'{primary["interface_type"]} · {primary["interface_status"]}', "x": 50, "y": 23},
        {"id": "router", "label": "Local Router", "kind": "router", "status": router_status, "detail": "Local network path", "x": 50, "y": 39},
        {"id": "gateway", "label": "Gateway", "kind": "gateway", "status": gateway_status, "detail": "Default route reachability", "x": 29, "y": 56},
        {"id": "dns", "label": "DNS Resolver", "kind": "dns", "status": dns_status, "detail": "Name resolution probe", "x": 71, "y": 56},
        {"id": "internet", "label": "Internet", "kind": "internet", "status": internet_status, "detail": f'{status["latency"]} ms · {status["packet_loss"]}% loss', "x": 50, "y": 73},
        {"id": "cloud", "label": "Cloud Services", "kind": "cloud", "status": cloud_status, "detail": "External service reachability", "x": 50, "y": 89},
        {"id": "backup", "label": "Backup Interface", "kind": "backup", "status": backup_status, "detail": "Standby path · no automatic switch", "x": 24, "y": 39},
    ]
    links = [
        {"source": "device", "target": "interface", "status": interface_status, "label": "Local adapter"},
        {"source": "interface", "target": "router", "status": router_status, "label": "LAN / Wi-Fi"},
        {"source": "router", "target": "gateway", "status": gateway_status, "label": "Default route"},
        {"source": "router", "target": "dns", "status": dns_status, "label": "DNS query"},
        {"source": "gateway", "target": "internet", "status": gateway_status if internet_status != "failed" else "failed", "label": "Internet route"},
        {"source": "dns", "target": "internet", "status": dns_status if internet_status != "failed" else "failed", "label": "Name resolution"},
        {"source": "internet", "target": "cloud", "status": internet_status, "label": "External services"},
        {"source": "device", "target": "backup", "status": backup_status, "label": "Failover standby"},
    ]
    return {
        "mode": monitoring["mode"],
        "scenario": scenario,
        "updated_at": datetime.utcnow().isoformat() + "Z",
        "summary": {
            "connection_status": status["status"],
            "latency": status["latency"],
            "packet_loss": status["packet_loss"],
            "jitter": status["jitter"],
            "dns_response": status["dns_response"],
            "health_score": status["health_score"],
        },
        "nodes": nodes,
        "links": links,
        "interfaces": interfaces,
    }


@app.post("/api/network/mode")
def set_network_mode(payload: ModeInput):
    monitoring["mode"] = payload.mode
    if payload.mode == "real":
        simulation.update({"state": "stopped", "scenario": None, "started_at": None})
        message = "Real network monitoring enabled"
    else:
        message = "Simulation mode enabled; real network monitoring paused"
    with SessionLocal() as session:
        add_event(session, "monitoring_mode_changed", "info", message)
    return {"mode": monitoring["mode"], "message": message, "simulation": simulation}


@app.post("/api/simulation/start")
def start_simulation(payload: SimulationInput):
    simulation.update({"state": "running", "scenario": payload.scenario, "interval": payload.interval_seconds, "started_at": datetime.utcnow().isoformat()})
    monitoring["mode"] = "simulation"
    with SessionLocal() as session:
        add_event(session, "simulation_started", "info", f"Started virtual {payload.scenario} scenario")
    return {"message": "Simulation started", "simulation": simulation}


@app.post("/api/simulation/pause")
def pause_simulation():
    simulation["state"] = "paused"
    return {"simulation": simulation}


@app.post("/api/simulation/resume")
def resume_simulation():
    if not simulation["scenario"]:
        raise HTTPException(400, "No simulation scenario selected")
    simulation["state"] = "running"
    return {"simulation": simulation}


@app.post("/api/simulation/stop")
def stop_simulation():
    simulation.update({"state": "stopped", "scenario": None, "started_at": None})
    monitoring["mode"] = "real"
    with SessionLocal() as session:
        add_event(session, "simulation_stopped", "info", "Simulation stopped; real monitoring restored")
    return {"message": "Simulation stopped", "simulation": simulation}


@app.get("/api/recovery/status")
def recovery_status():
    status = network_status()
    interfaces = interface_inventory()
    backup = next((i for i in interfaces if i["is_backup"] and i["interface_status"] == "available"), None)
    return {
        "failure_detected": status["status"] != "online",
        "failure_type": "connectivity_failure",
        "selected_interface": backup["interface_name"] if backup else None,
        "backup_available": backup is not None,
        "recovery_status": "standby" if status["status"] != "online" else "restored",
    }


@app.post("/api/recovery/execute")
def execute_recovery():
    status = network_status()
    backup = next((i for i in interface_inventory() if i["is_backup"] and i["interface_status"] == "available"), None)
    if status["status"] == "online":
        result = "No recovery required"
    elif not backup:
        result = "No eligible backup interface; manual action required"
    else:
        result = "Simulation-only backup route evaluated"
    with SessionLocal() as session:
        session.add(RecoveryLog(failure_type="connectivity_failure", selected_interface=backup["interface_name"] if backup else "none", recovery_action="Evaluate backup and verify restoration", recovery_result=result))
        add_event(session, "recovery_attempted", "warning" if "manual" in result else "info", result)
    return {"result": result, "verified": status["status"] == "online"}


@app.get("/api/offline/tasks")
def offline_tasks():
    with SessionLocal() as session:
        rows = session.query(OfflineTask).order_by(OfflineTask.created_at.desc()).all()
        return [{"id": r.id, "title": r.task_title, "description": r.task_description, "created_at": r.created_at.isoformat(), "sync_status": r.sync_status, "operation_id": r.operation_id} for r in rows]


@app.post("/api/offline/tasks")
def create_offline_task(payload: TaskInput):
    operation_id = str(uuid.uuid4())
    with SessionLocal() as session:
        row = OfflineTask(task_title=payload.title, task_description=payload.description, sync_status="pending", operation_id=operation_id)
        session.add(row)
        session.commit()
        session.refresh(row)
        add_event(session, "offline_task_created", "info", f"Created local task: {payload.title}")
        return {"id": row.id, "title": row.task_title, "description": row.task_description, "created_at": row.created_at.isoformat(), "sync_status": row.sync_status, "operation_id": row.operation_id}


@app.post("/api/sync/execute")
def sync_execute():
    with SessionLocal() as session:
        pending = session.query(OfflineTask).filter_by(sync_status="pending").all()
        for row in pending:
            row.sync_status = "synced"
        session.commit()
        add_event(session, "synchronization_completed", "info", f"Synchronized {len(pending)} pending operations")
        return {"synchronized": len(pending), "duplicate_prevention": "operation_id"}


@app.get("/api/ai/anomalies")
def anomalies():
    with SessionLocal() as session:
        rows = session.query(NetworkMetric).order_by(NetworkMetric.id.desc()).limit(25).all()
    if len(rows) < 5:
        return {"anomaly_detected": False, "anomaly_score": 0.0, "mode": "insufficient-data", "label": "Simulated or actual measured results"}
    values = [[r.latency, r.packet_loss, r.jitter] for r in rows]
    try:
        from sklearn.ensemble import IsolationForest
        model = IsolationForest(contamination=0.15, random_state=42)
        scores = model.fit(values).decision_function(values)
        anomaly = bool(scores[0] < sorted(scores)[int(len(scores) * 0.15)])
        score = round(float(abs(scores[0])), 3)
    except Exception:
        anomaly = bool(rows[0].packet_loss > 10 or rows[0].latency > 250)
        score = round(min(1.0, (rows[0].packet_loss / 30 + rows[0].latency / 500) / 2), 3)
    return {"anomaly_detected": anomaly, "anomaly_score": score, "mode": "actual-measurements", "label": "Analysis of measured/simulated metrics"}


@app.get("/api/ai/predictions")
def predictions():
    status = network_status()
    if status["latency"] > 300 or status["packet_loss"] > 12:
        prediction = "High likelihood of network instability"
        probability = 0.82
    elif status["latency"] > 100 or status["packet_loss"] > 5:
        prediction = "Possible near-term degradation"
        probability = 0.58
    else:
        prediction = "Stable conditions expected"
        probability = 0.18
    recommendations = []
    if status["packet_loss"] > 5:
        recommendations.append("Investigate packet loss and gateway connectivity.")
    if status["latency"] > 100:
        recommendations.append("Monitor increasing latency and consider an alternative connection.")
    if status["dns_response"] == 0:
        recommendations.append("Check DNS resolution and router configuration.")
    if not recommendations:
        recommendations.append("No action required; continue monitoring.")
    with SessionLocal() as session:
        session.add(AIAnalysis(anomaly_score=probability, prediction=prediction, recommendation=" ".join(recommendations), analysis_mode=status["mode"]))
        session.commit()
    return {"prediction": prediction, "probability": probability, "recommendations": recommendations, "mode": status["mode"], "guaranteed": False}


@app.get("/api/analytics/summary")
def analytics_summary():
    with SessionLocal() as session:
        rows = session.query(NetworkMetric).order_by(NetworkMetric.timestamp.desc()).limit(500).all()
        outages = session.query(OutageEvent).all()
        recovery = session.query(RecoveryLog).all()
    if not rows:
        return {"uptime": 100, "average_latency": 0, "max_latency": 0, "packet_loss": 0, "outage_duration": 0, "mean_time_to_recovery": 0, "failure_frequency": 0, "recovery_success_rate": 100}
    online = sum(r.connection_status == "online" for r in rows)
    durations = [r.duration or 0 for r in outages]
    successful = sum(r.recovery_result.lower().startswith(("no recovery", "simulation")) for r in recovery)
    return {
        "uptime": round(online / len(rows) * 100, 2),
        "average_latency": round(sum(r.latency for r in rows) / len(rows), 2),
        "max_latency": round(max(r.latency for r in rows), 2),
        "packet_loss": round(sum(r.packet_loss for r in rows) / len(rows), 2),
        "outage_duration": round(sum(durations), 2),
        "mean_time_to_recovery": round(sum(durations) / len(durations), 2) if durations else 0,
        "failure_frequency": len(outages),
        "recovery_success_rate": round(successful / len(recovery) * 100, 2) if recovery else 100,
    }


@app.get("/api/events")
def events(limit: int = 50):
    with SessionLocal() as session:
        rows = session.query(SystemEvent).order_by(SystemEvent.id.desc()).limit(min(limit, 200)).all()
        return [{"id": r.id, "timestamp": r.timestamp.isoformat() + "Z", "event_type": r.event_type, "severity": r.severity, "description": r.description} for r in reversed(rows)]


@app.get("/api/reports/export")
def export_report():
    with SessionLocal() as session:
        rows = session.query(NetworkMetric).order_by(NetworkMetric.timestamp.desc()).limit(500).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["timestamp", "latency", "packet_loss", "jitter", "dns_response", "connection_status", "monitoring_mode"])
    for row in reversed(rows):
        writer.writerow([row.timestamp.isoformat(), row.latency, row.packet_loss, row.jitter, row.dns_response, row.connection_status, row.monitoring_mode])
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=network-report.csv"})


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
