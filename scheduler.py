import threading
import time


class Scheduler:
    def __init__(self, state, mqtt, token: str):
        self.state = state
        self.mqtt = mqtt
        self.token = token
        self.running = True
        self.pending_actions = {}
        self.pending_ttl_seconds = 15

    def start(self):
        thread = threading.Thread(target=self.loop, daemon=True)
        thread.start()

    def loop(self):
        while self.running:
            try:
                self.cleanup_pending()
                self.reconcile()
            except Exception as e:
                print("[SCHEDULER] error:", e)

            config = self.state.get_config()
            interval = int(config.get("reconcile_interval_seconds", 5))
            time.sleep(interval)

    def cleanup_pending(self):
        now = time.time()
        expired = [
            key for key, ts in self.pending_actions.items()
            if now - ts > self.pending_ttl_seconds
        ]

        for key in expired:
            self.pending_actions.pop(key, None)

    def is_pending(self, key):
        return key in self.pending_actions

    def mark_pending(self, key):
        self.pending_actions[key] = time.time()

    def clear_related_pending(self, node_id, running_services):
        actual_services = {
            svc.get("service")
            for svc in running_services
            if svc.get("service")
        }

        actual_names = {
            svc.get("name")
            for svc in running_services
            if svc.get("name")
        }

        for key in list(self.pending_actions.keys()):
            key_node, action, value = key

            if key_node != node_id:
                continue

            if action == "deploy" and value in actual_services:
                self.pending_actions.pop(key, None)

            if action == "stop" and value not in actual_names:
                self.pending_actions.pop(key, None)

    def reconcile(self):
        config = self.state.get_config()

        if not config.get("scheduler_enabled", True):
            return

        nodes = self.state.get_nodes()
        desired = self.state.get_desired()
        max_services = int(config.get("max_services_per_node", 5))

        for node_id, desired_services in desired.items():
            node_data = nodes.get(node_id)

            if not node_data:
                continue

            running_services = node_data.get("running_services", []) or []

            self.clear_related_pending(node_id, running_services)

            current_services = [
                svc.get("service")
                for svc in running_services
                if svc.get("service")
            ]

            current_service_set = set(current_services)
            desired_service_set = set(desired_services)

            for service in desired_services:
                if service in current_service_set:
                    continue

                if len(current_service_set) >= max_services:
                    self.state.add_event(
                        "deploy_skipped",
                        f"Deploy skipped: {service} on {node_id}",
                        {"node_id": node_id, "service": service, "reason": "max_services_reached"},
                    )
                    continue

                action_key = (node_id, "deploy", service)

                if self.is_pending(action_key):
                    continue

                topic = self.mqtt.topic("commands", node_id)

                self.mqtt.publish(
                    topic,
                    {
                        "action": "deploy",
                        "node_id": node_id,
                        "service": service,
                        "token": self.token,
                    },
                )

                self.mark_pending(action_key)

                self.state.add_event(
                    "deploy_sent",
                    f"Deploy sent: {service} -> {node_id}",
                    {"node_id": node_id, "service": service},
                )

                current_service_set.add(service)
                time.sleep(0.2)

            for svc in running_services:
                service = svc.get("service")
                name = svc.get("name")

                if not service or not name:
                    continue

                if service in desired_service_set:
                    continue

                action_key = (node_id, "stop", name)

                if self.is_pending(action_key):
                    continue

                topic = self.mqtt.topic("commands", node_id)

                self.mqtt.publish(
                    topic,
                    {
                        "action": "stop",
                        "node_id": node_id,
                        "name": name,
                        "token": self.token,
                    },
                )

                self.mark_pending(action_key)

                self.state.add_event(
                    "stop_sent",
                    f"Stop sent: {name} from {node_id}",
                    {"node_id": node_id, "container": name, "service": service},
                )

                time.sleep(0.2)