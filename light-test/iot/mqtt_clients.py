import json
import paho.mqtt.client as mqtt


class MqttConfig:
    """
    Configuration de connexion MQTT.
    """
    def __init__(self, host='localhost', port=1883, client_id='', keepalive=60):
        self.host = host
        self.port = port
        self.client_id = client_id
        self.keepalive = keepalive


class BaseIoTClient:
    """
    Client MQTT de base avec gestion des callbacks par topic.
    """
    def __init__(self, config: MqttConfig):
        self.client = mqtt.Client(
            client_id=config.client_id,
            protocol=mqtt.MQTTv5
        )

        self.host = config.host
        self.port = config.port
        self.keepalive = config.keepalive

        self._callbacks = {}

        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        """Callback appelé lors de la connexion au broker MQTT."""
        if reason_code == 0:
            print(f"Connecté au courtier MQTT (code={reason_code})")
        else:
            print(f"Échec de connexion (code={reason_code})")

    def _on_disconnect(self, client, userdata, reason_code, properties=None):
        """Callback appelé lors de la déconnexion du broker MQTT."""
        print(f"Déconnecté du courtier MQTT (code={reason_code})")

    def _on_message(self, client, userdata, message):
        """Callback global dispatchant les messages vers les callbacks abonnés."""
        try:
            payload = json.loads(message.payload.decode("utf-8"))
        except Exception:
            payload = message.payload

        for topic_filter, callback in self._callbacks.items():
            if mqtt.topic_matches_sub(topic_filter, message.topic):
                callback(payload)
                break

    def connect(self):
        """Connecte le client MQTT et démarre la boucle réseau."""
        self.client.connect(self.host, self.port, self.keepalive)
        self.client.loop_start()

    def subscribe(self, topic, callback):
        """Abonne un callback à un topic MQTT."""
        self._callbacks[topic] = callback
        self.client.subscribe(topic)

    def publish(self, topic, payload):
        """Publie un message sur un topic MQTT."""
        payload_str = json.dumps(payload) if isinstance(payload, dict) else str(payload)
        self.client.publish(topic, payload_str)

    def disconnect(self):
        """Déconnecte proprement le client MQTT."""
        self.client.loop_stop()
        self.client.disconnect()


class CameraClient(BaseIoTClient):
    """
    Client caméra envoyant des métriques de trafic.
    """
    def __init__(self, config: MqttConfig):
        super().__init__(config)

    def send_detailed_metrics(self, junction_id, queue_ns, queue_ew, pedestrians):
        """Envoie les métriques détaillées d'un carrefour."""
        payload = {
            "junction_id": junction_id,
            "queue_ns": queue_ns,
            "queue_ew": queue_ew,
            "pedestrians": pedestrians
        }
        self.publish(f"traffic/camera/{junction_id}/metrics", payload)


class LightClient(BaseIoTClient):
    """
    Client feu tricolore recevant les commandes du Brain.
    """
    def __init__(self, config: MqttConfig, junction_id, callback):
        super().__init__(config)
        self.junction_id = junction_id
        self._user_callback = callback

    def start_listening(self):
        """Démarre l'écoute des commandes de feu pour un carrefour."""
        self.connect()
        topic = f"traffic/junction/{self.junction_id}/command"

        def _on_light_message(payload):
            command = payload.get("state") if isinstance(payload, dict) else payload
            if command:
                self._user_callback(command)

        self.subscribe(topic, _on_light_message)
