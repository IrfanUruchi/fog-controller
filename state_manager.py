import json
import os
import threading
import time
from typing import Any, Dict, List


STATE_FILE = os.getenv("STATE_FILE", "/app/runtime_state.json")


class StateManager:
    def __init__(self):
        self._lock = threading.RLock()

        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.desired_state: Dict[str, List[str]] = {}
        self.events: List[Dict[str, Any]] = []

        self.config: Dict[str, Any] = {
            "scheduler_enabled": True,
            "max_services_per_node": 5,
            "auto_balance": False,
            "reconcile_interval_seconds": 5,
        }

        self.load()

    def load(self):
        if not os.path.exists(STATE_FILE):
            return

        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.desired_state = data.get("desired_state", {})
            self.config.update(data.get("config", {}))
            self.events = data.get("events", [])[:100]
        except Exception:
            pass

    def save(self):
        try:
            data = {
                "desired_state": self.desired_state,
                "config": self.config,
                "events": self.events[:100],
            }

            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def add_event(self, event_type: str, message: str, data: Dict[str, Any] | None = None):
        with self._lock:
            self.events.insert(0, {
                "timestamp": int(time.time()),
                "type": event_type,
                "message": message,
                "data": data or {},
            })

            self.events = self.events[:100]
            self.save()

    def get_events(self):
        with self._lock:
            return self.events

    def update_node(self, node_id: str, data: Dict[str, Any]):
        with self._lock:
            self.nodes[node_id] = {
                **self.nodes.get(node_id, {}),
                **data,
            }

    def get_nodes(self):
        with self._lock:
            return self.nodes

    def set_desired(self, node_id: str, services: List[str]):
        with self._lock:
            clean_services = list(dict.fromkeys(services))
            self.desired_state[node_id] = clean_services
            self.save()

    def get_desired(self):
        with self._lock:
            return self.desired_state

    def get_config(self):
        with self._lock:
            return self.config

    def update_config(self, updates: Dict[str, Any]):
        with self._lock:
            self.config.update(updates)
            self.save()