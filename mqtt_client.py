import json
import os
import paho.mqtt.client as mqtt


class MQTTClient:
    def __init__(self, state_manager):
        self.state = state_manager
        self.client = mqtt.Client()

        # 🔥 ENV CONFIG
        self.base_topic = os.getenv("MQTT_BASE_TOPIC", "iot/nodes")

    # ---------------- TOPIC BUILDER ---------------- #

    def topic(self, name: str, node_id: str | None = None):
        if name == "heartbeat":
            return f"{self.base_topic}/heartbeat"

        if name == "status":
            return f"{self.base_topic}/status"

        if name == "alerts":
            return f"{self.base_topic}/alerts"

        if name == "commands" and node_id:
            return f"{self.base_topic}/{node_id}/commands"

        raise ValueError(f"Unknown topic: {name}")

    # ---------------- MQTT EVENTS ---------------- #

    def on_connect(self, client, userdata, flags, rc):
        print(f"[MQTT] connected rc={rc}")

        client.subscribe(self.topic("heartbeat"), qos=1)
        client.subscribe(self.topic("status"), qos=1)
        client.subscribe(self.topic("alerts"), qos=1)

    def on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return

        node_id = payload.get("node_id")
        if not node_id:
            return

        if msg.topic.endswith("heartbeat"):
            self.state.update_node(node_id, {
                "last_heartbeat": payload,
                "metrics": payload.get("metrics", {}),
                "running_services": payload.get("running_services", []),
            })

        elif msg.topic.endswith("status"):
            self.state.update_node(node_id, {
                "last_status": payload,
                "running_services": payload.get("running_services", []),
            })

        elif msg.topic.endswith("alerts"):
            self.state.update_node(node_id, {
                "last_alert": payload,
            })

    # ---------------- START ---------------- #

    def start(self, host: str, port: int):
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message

        print(f"[MQTT] connecting to {host}:{port}")
        self.client.connect(host, port, 60)
        self.client.loop_start()

    # ---------------- PUBLISH ---------------- #

    def publish(self, topic: str, payload: dict):
        self.client.publish(topic, json.dumps(payload), qos=1)