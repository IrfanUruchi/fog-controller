# Fog Controller

Fog Controller is the central orchestration dashboard for the Intelligent Fog Orchestration System.

It keeps track of connected IoT Smart Nodes, stores the desired workload state, publishes orchestration commands through MQTT, receives telemetry, and records runtime events. The controller does not run workloads directly. Its role is to define what should be running on each fog node, while the node agents handle the actual Docker deployment and reconciliation locally.

The controller is designed to work in local development, same-network deployments, and remote multi-device setups through Tailscale. As long as the controller and nodes can reach the same MQTT broker, the system can coordinate workloads across multiple machines.

## Runtime Model

The controller follows a desired-state model. A user selects the workloads expected on each node, and the controller stores that state. The IoT Smart Nodes receive the update through MQTT, compare it with their local Docker runtime, and start or stop containers as needed.

This keeps the control layer separated from the execution layer. The controller focuses on orchestration, visibility, and coordination, while each node remains responsible for its own local runtime.

## Docker Image

```text
irfanuruchi/fog-controller:latest
```

The image is published for:

```text
linux/amd64
linux/arm64
```

## Configuration

For local Docker Desktop development, the MQTT broker can usually be reached through:

```bash
MQTT_HOST=host.docker.internal
MQTT_PORT=1883
```

For a LAN or Tailscale deployment, replace the MQTT host with the broker machine address:

```bash
MQTT_HOST=192.168.x.x
```

or:

```bash
MQTT_HOST=100.x.x.x
```

The controller also uses a shared device token when publishing protected commands:

```bash
DEVICE_TOKEN=changeme
```

If the Fog Intelligence LLM service is enabled, the controller can call it through:

```bash
FOG_INTELLIGENCE_URL=http://host.docker.internal:8001
```

## Run

```bash
docker run -d \
  --name fog-controller \
  -p 8001:8001 \
  -e MQTT_HOST=host.docker.internal \
  -e MQTT_PORT=1883 \
  -e DEVICE_TOKEN=changeme \
  -e FOG_INTELLIGENCE_URL=http://host.docker.internal:8001 \
  irfanuruchi/fog-controller:latest
```

Open the dashboard:

```text
http://localhost:8001
```

## Desired State Example

```text
node-1:
  - promatch
  - fluidlab

node-2:
  - integral-calculator
  - cnn-edge-classifier
```

After this state is applied, `node-1` runs ProMatch and FluidLab CFD, while `node-2` runs the Integral Calculator and CNN Edge Classifier. The controller displays the resulting node status, workload state, telemetry, and event log entries.

## Workload Access

When running on one local development machine, the deployed workloads are usually available at:

```text
ProMatch:              http://localhost:3000
FluidLab CFD:          http://localhost:8082
Integral Calculator:   http://localhost:5050
CNN Edge Classifier:   http://localhost:8600/ui
```

In distributed deployments, replace `localhost` with the IP address or Tailscale address of the node that is running the workload.

## Related Repositories

```text
https://github.com/IrfanUruchi/intelligent-fog-orchestration-system
https://github.com/IrfanUruchi/iot-smart-node
https://github.com/IrfanUruchi/fog-intelligence-llm
https://github.com/IrfanUruchi/cnn-edge-classifier
```

## Author

Irfan Uruçi  
South East European University  
Intelligent Systems Course Project  
Academic Year 2026
