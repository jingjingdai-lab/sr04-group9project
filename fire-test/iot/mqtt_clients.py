import json
import logging
import threading
import uuid
import time
from typing import Callable, Dict, Any, Optional
import paho.mqtt.client as mqtt

logging.basicConfig(level=logging.INFO, format='%(asctime)s - [%(levelname)s] - %(message)s')

class MqttConfig:
    def __init__(self, host="localhost", port=1883, client_id=None):
        self.host = host
        self.port = port
        self.client_id = client_id or f"client_{uuid.uuid4().hex[:6]}"

class BaseIoTClient:
    def __init__(self, config: MqttConfig):
        self.config = config
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=self.config.client_id,
            protocol=mqtt.MQTTv5
        )
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.callbacks: Dict[str, Callable] = {}
        self.connected = False

    def connect(self):
        try:
            self.client.connect(self.config.host, self.config.port, 60)
            self.client.loop_start()
        except Exception as e:
            logging.error(f"Erreur connexion MQTT: {e}")

    def disconnect(self):
        self.client.loop_stop()
        self.client.disconnect()

    def subscribe(self, topic, callback):
        self.callbacks[topic] = callback
        if self.connected:
            self.client.subscribe(topic)

    def publish(self, topic, payload):
        if self.connected:
            self.client.publish(topic, json.dumps(payload), qos=1)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            logging.info(f"Connecté ({self.config.client_id})")
            self.connected = True
            for topic in self.callbacks:
                client.subscribe(topic)
        else:
            logging.error(f"Échec connexion: {reason_code}")

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties):
        logging.warning(f"Déconnecté: {reason_code}")
        self.connected = False

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
            if msg.topic in self.callbacks:
                self.callbacks[msg.topic](payload)
        except Exception as e:
            logging.error(f"Erreur lecture message: {e}")

class CameraClient(BaseIoTClient):
    def send_detailed_metrics(self, junction_id, q_ns, q_ew, peds):
        data = {
            "junction_id": junction_id,
            "queue_ns": q_ns,
            "queue_ew": q_ew,
            "pedestrians": peds,
            "timestamp": time.time()
        }
        self.publish(f"traffic/camera/{junction_id}/metrics", data)

class LightClient(BaseIoTClient):
    def __init__(self, config, junction_id, on_command: Callable[[str], None]):
        super().__init__(config)
        self.junction_id = junction_id
        self.on_command = on_command

    def start_listening(self):
        self.connect()
        self.subscribe(f"traffic/junction/{self.junction_id}/command", self._handle_command)

    def _handle_command(self, payload):
        state = payload.get("state") # "NS_GREEN" or "EW_GREEN"
        if state:
            self.on_command(state)