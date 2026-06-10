import os
from typing import Optional
from fastapi.staticfiles import StaticFiles

import requests
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from mqtt_client import MQTTClient
from scheduler import Scheduler
from state_manager import StateManager


MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN", "changeme")
FOG_AI_URL = os.getenv("FOG_AI_URL", "")

app = FastAPI(title="Fog Controller")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

state = StateManager()
mqtt = MQTTClient(state)
scheduler = Scheduler(state, mqtt, token=DEVICE_TOKEN)


@app.on_event("startup")
def startup():
    mqtt.start(host=MQTT_HOST, port=MQTT_PORT)
    scheduler.start()
    state.add_event(
        "controller_started",
        "Fog controller started",
        {"mqtt_host": MQTT_HOST, "mqtt_port": MQTT_PORT},
    )


@app.get("/")
def root():
    return {
        "name": "Fog Controller",
        "status": "running",
    }


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(request, "dashboard.html")


@app.get("/nodes")
def get_nodes():
    return state.get_nodes()


@app.get("/desired")
def get_desired():
    return state.get_desired()


@app.get("/config")
def get_config():
    return state.get_config()


@app.get("/events")
def get_events():
    return state.get_events()


@app.get("/ai-summary")
def ai_summary():
    nodes = state.get_nodes()
    desired = state.get_desired()
    events = state.get_events()[:10]

    fallback = build_local_summary(nodes, desired, events)

    if not FOG_AI_URL:
        return {
            "mode": "local-rule-summary",
            "summary": fallback,
            "recommendation": "Set FOG_AI_URL to enable the dedicated fog intelligence service.",
            "risk_level": "unknown",
            "confidence": "medium",
        }

    try:
        response = requests.post(
            FOG_AI_URL,
            json={
                "nodes": nodes,
                "events": events,
                "desired_state": desired,
            },
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()

        return {
            "mode": data.get("mode", "fog-intelligence-service"),
            "summary": data.get("summary", fallback),
            "recommendation": data.get("recommendation", ""),
            "risk_level": data.get("risk_level", "unknown"),
            "confidence": data.get("confidence", "medium"),
        }

    except Exception as exc:
        return {
            "mode": "local-rule-summary",
            "summary": fallback,
            "recommendation": f"Fog intelligence service unavailable: {exc}",
            "risk_level": "unknown",
            "confidence": "medium",
        }


class SetServices(BaseModel):
    node_id: str
    services: list[str]


class Deploy(BaseModel):
    node_id: str
    service: str
    name: Optional[str] = None


class Stop(BaseModel):
    node_id: str
    name: str


class UpdateConfig(BaseModel):
    scheduler_enabled: Optional[bool] = None
    max_services_per_node: Optional[int] = None
    auto_balance: Optional[bool] = None
    reconcile_interval_seconds: Optional[int] = None


@app.post("/set-services")
def set_services(data: SetServices):
    clean_services = list(dict.fromkeys(data.services))
    state.set_desired(data.node_id, clean_services)

    state.add_event(
        "desired_state_changed",
        f"Desired services for {data.node_id} changed",
        {"node_id": data.node_id, "services": clean_services},
    )

    return {
        "status": "ok",
        "desired_state": state.get_desired(),
    }


@app.post("/deploy")
def deploy(data: Deploy):
    payload = {
        "action": "deploy",
        "node_id": data.node_id,
        "service": data.service,
        "token": DEVICE_TOKEN,
    }

    if data.name:
        payload["name"] = data.name

    mqtt.publish(
        mqtt.topic("commands", data.node_id),
        payload,
    )

    state.add_event(
        "manual_deploy_sent",
        f"Manual deploy sent: {data.service} -> {data.node_id}",
        {"node_id": data.node_id, "service": data.service, "name": data.name},
    )

    return {
        "status": "sent",
        "payload": payload,
    }


@app.post("/stop")
def stop(data: Stop):
    payload = {
        "action": "stop",
        "node_id": data.node_id,
        "name": data.name,
        "token": DEVICE_TOKEN,
    }

    mqtt.publish(
        mqtt.topic("commands", data.node_id),
        payload,
    )

    state.add_event(
        "manual_stop_sent",
        f"Manual stop sent: {data.name} from {data.node_id}",
        {"node_id": data.node_id, "name": data.name},
    )

    return {
        "status": "sent",
        "payload": payload,
    }


@app.post("/config")
def update_config(data: UpdateConfig):
    updates = {
        key: value
        for key, value in data.dict().items()
        if value is not None
    }

    state.update_config(updates)

    state.add_event(
        "config_updated",
        "Controller runtime config updated",
        updates,
    )

    return {
        "status": "updated",
        "config": state.get_config(),
    }


def build_local_summary(nodes, desired, events):
    if not nodes:
        return "No IoT nodes are currently reporting to the fog controller."

    lines = []

    for node_id, node in nodes.items():
        metrics = node.get("metrics", {})
        running = node.get("running_services", [])
        wanted = desired.get(node_id, [])

        cpu = float(metrics.get("cpu_percent", 0) or 0)
        ram = float(metrics.get("ram_percent", 0) or 0)
        disk = float(metrics.get("disk_percent", 0) or 0)

        if cpu < 50 and ram < 70 and disk < 80:
            health = "healthy"
        elif cpu < 80 and ram < 85 and disk < 90:
            health = "moderately loaded"
        else:
            health = "under high load"

        lines.append(
            f"{node_id} is {health}. CPU is {cpu}%, RAM is {ram}%, disk is {disk}%. "
            f"Running services: {format_services(running)}. Desired services: {wanted or 'none'}."
        )

    if events:
        latest = events[0]
        lines.append(f"Latest controller event: {latest.get('message', 'unknown event')}.")

    lines.append(
        "Recommendation: keep deterministic deploy and stop control in the scheduler, while using the AI layer for explanation and decision support."
    )

    return " ".join(lines)


def format_services(services):
    if not services:
        return "none"

    names = []

    for svc in services:
        name = svc.get("name", "unknown")
        service = svc.get("service", "unknown")
        status = svc.get("status", "unknown")
        names.append(f"{name} ({service}, {status})")

    return ", ".join(names)