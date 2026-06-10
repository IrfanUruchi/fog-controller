import os
import subprocess
import sys


def run():
    api_port = os.getenv("API_PORT", "8000")

    subprocess.run([
        "uvicorn",
        "app:app",
        "--host",
        "0.0.0.0",
        "--port",
        api_port,
    ])


def setup_info():
    print("""
Fog Controller image

Required env:
  MQTT_HOST       MQTT broker IP/hostname
  MQTT_PORT       MQTT broker port
  DEVICE_TOKEN    same token used by IoT nodes
  API_PORT        controller API port

Example:
  docker run -d \\
    --name fog-controller \\
    -p 8000:8000 \\
    -v fog_controller_data:/app/data \\
    -e MQTT_HOST=192.168.1.50 \\
    -e MQTT_PORT=1883 \\
    -e DEVICE_TOKEN=changeme \\
    fog-controller

Runtime config is changed live using:
  POST /config
  POST /set-services
""")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"

    if cmd == "run":
        run()
    elif cmd == "help":
        setup_info()
    else:
        print("Unknown command. Use: run or help")
        sys.exit(1)