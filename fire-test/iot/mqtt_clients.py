import json
import paho.mqtt.client as mqtt

class MqttConfig:
    def __init__(self, host='localhost', port=1883, client_id='', keepalive=60):
        self.host = host
        self.port = port
        self.client_id = client_id
        self.keepalive = keepalive

class BaseIoTClient:
    def __init__(self, config: MqttConfig):
        # Initialisation du client MQTT avec protocole MQTT v5.0
        self.client = mqtt.Client(client_id=config.client_id, protocol=mqtt.MQTTv5)
        self.host = config.host
        self.port = config.port
        self.keepalive = config.keepalive
        # Dictionnaire pour stocker les callbacks par topic
        self._callbacks = {}
        # Configuration des callbacks de base
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        # Un callback global on_message dispatchera vers les callbacks spécifiques
        self.client.on_message = self._on_message

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        # Callback appelé à la connexion au broker MQTT
        if reason_code == 0:
            print(f"Connecté au courtier MQTT (code={reason_code})")
        else:
            print(f"Échec de connexion (code={reason_code})")

    def _on_disconnect(self, client, userdata, reason_code, properties=None):
        # Callback appelé lors de la déconnexion du broker
        print(f"Déconnecté du courtier MQTT (code={reason_code})")

    def _on_message(self, client, userdata, message):
        # Callback global appelé pour chaque message reçu sur les topics souscrits
        try:
            payload_str = message.payload.decode('utf-8')
            payload = json.loads(payload_str)
        except Exception:
            payload = message.payload  # Si ce n'est pas du JSON, on passe les données brutes
        # Recherche d'un callback correspondant au topic (en gérant les jokers MQTT)
        for topic_filter, callback in self._callbacks.items():
            if mqtt.topic_matches_sub(topic_filter, message.topic):
                callback(payload)
                break

    def connect(self):
        # Connexion au broker MQTT et démarrage du loop réseau en arrière-plan
        self.client.connect(self.host, self.port, self.keepalive)
        self.client.loop_start()

    def subscribe(self, topic, callback):
        # S'abonner à un topic MQTT et enregistrer le callback associé
        self._callbacks[topic] = callback
        self.client.subscribe(topic)
    
    def publish(self, topic, payload):
        # Publier un message sur un topic MQTT (encodage JSON si payload est un dict)
        if isinstance(payload, dict):
            payload_str = json.dumps(payload)
        else:
            payload_str = str(payload)
        # Publication QoS0 par défaut (fire-and-forget)
        self.client.publish(topic, payload_str)

    def disconnect(self):
        # Déconnexion propre du client MQTT
        self.client.loop_stop()
        self.client.disconnect()

class CameraClient(BaseIoTClient):
    def __init__(self, config: MqttConfig):
        super().__init__(config)
    def send_detailed_metrics(self, junction_id, queue_ns, queue_ew, pedestrians):
        # Préparer et envoyer les métriques détaillées sur le topic caméra correspondant
        payload = {
            "junction_id": junction_id,
            "queue_ns": queue_ns,
            "queue_ew": queue_ew,
            "pedestrians": pedestrians
        }
        self.publish(f"traffic/camera/{junction_id}/metrics", payload)

class LightClient(BaseIoTClient):
    def __init__(self, config: MqttConfig, junction_id, callback):
        super().__init__(config)
        self.junction_id = junction_id
        # Stocker le callback utilisateur (par exemple SimulationApp._on_cmd)
        self._user_callback = callback

    def start_listening(self):
        # Connexion et abonnement au topic de commande des feux pour ce carrefour
        self.connect()
        topic = f"traffic/junction/{self.junction_id}/command"
        # Callback interne pour traiter les messages de commande et appeler le callback utilisateur
        def _on_light_message(payload):
            # Extraire la commande de feu (payload attendu sous forme {"state": "..."} )
            command = payload.get("state") if isinstance(payload, dict) else payload
            if command:
                # Appeler le callback utilisateur avec la commande de feu (ex: "NS_GREEN" ou "EW_GREEN")
                self._user_callback(command)
        self.subscribe(topic, _on_light_message)
