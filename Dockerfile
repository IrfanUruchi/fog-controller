FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/data

# 🔥 ENV CONFIG
ENV MQTT_HOST=localhost
ENV MQTT_PORT=1883
ENV MQTT_BASE_TOPIC=iot/nodes
ENV DEVICE_TOKEN=changeme
ENV API_PORT=8000
ENV STATE_FILE=/app/data/runtime_state.json

EXPOSE 8000

ENTRYPOINT ["python", "entrypoint.py"]
CMD ["run"]