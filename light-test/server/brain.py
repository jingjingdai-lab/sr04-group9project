import time
from iot.mqtt_clients import BaseIoTClient, MqttConfig


class TrafficBrain(BaseIoTClient):
    """
    Cerveau de décision pour la gestion adaptative des feux de circulation.
    Utilise un algorithme de score pondéré basé sur voitures, piétons et temps d'attente.
    """
    def __init__(self):
        super().__init__(MqttConfig(client_id="server_brain"))

        self.junction_state = {
            "current_axis": "NS",
            "last_switch": time.time()
        }

        self.WEIGHT_CAR = 1.0
        self.WEIGHT_PED = 3.0
        self.WEIGHT_TIME = 0.5

        self.running = True

    def start(self):
        """Démarre le Brain et écoute les métriques MQTT."""
        self.connect()
        self.subscribe("traffic/camera/+/metrics", self._on_metrics)
        print("Cerveau démarré : Algorithme de Score Pondéré Actif.")

        while self.running:
            time.sleep(0.5)

    def _calculate_score(self, queue_length, pedestrians, wait_time):
        """Calcule le score de priorité pour un axe donné."""
        return (
            queue_length * self.WEIGHT_CAR
            + pedestrians * self.WEIGHT_PED
            + wait_time * self.WEIGHT_TIME
        )

    def _on_metrics(self, payload):
        """Callback appelé lors de la réception des métriques d'une caméra."""
        jid = payload["junction_id"]
        q_ns = payload["queue_ns"]
        q_ew = payload["queue_ew"]
        peds = payload["pedestrians"]

        current = self.junction_state["current_axis"]
        time_elapsed = time.time() - self.junction_state["last_switch"]

        if time_elapsed < 5.0:
            return

        wait_ns = time_elapsed if current == "EW" else 0
        wait_ew = time_elapsed if current == "NS" else 0

        peds_ns_pressure = 0
        peds_ew_pressure = 0

        if current == "NS":
            peds_ew_pressure = peds
        else:
            peds_ns_pressure = peds

        score_ns = self._calculate_score(q_ns, peds_ns_pressure, wait_ns)
        score_ew = self._calculate_score(q_ew, peds_ew_pressure, wait_ew)

        SWITCH_THRESHOLD = 1.2

        new_command = None

        if current == "NS":
            if score_ew > score_ns * SWITCH_THRESHOLD:
                new_command = "EW_GREEN"
            elif q_ns == 0 and score_ew > 5:
                new_command = "EW_GREEN"

        elif current == "EW":
            if score_ns > score_ew * SWITCH_THRESHOLD:
                new_command = "NS_GREEN"
            elif q_ew == 0 and score_ns > 5:
                new_command = "NS_GREEN"

        if new_command:
            target_axis = "EW" if new_command == "EW_GREEN" else "NS"
            self.junction_state["current_axis"] = target_axis
            self.junction_state["last_switch"] = time.time()

            print(
                f"DECISION {new_command} | "
                f"Scores -> NS: {score_ns:.1f} vs EW: {score_ew:.1f}"
            )

            self.publish(
                f"traffic/junction/{jid}/command",
                {"state": new_command}
            )

    def stop(self):
        """Arrête proprement le Brain."""
        self.running = False
        self.disconnect()
