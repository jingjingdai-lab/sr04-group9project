import time
from iot.mqtt_clients import BaseIoTClient, MqttConfig

class TrafficBrain(BaseIoTClient):
    def __init__(self):
        super().__init__(MqttConfig(client_id="server_brain"))
        self.junction_state = {
            "current_axis": "NS", 
            "last_switch": time.time()
        }
        self.running = True
        
    def start(self):
        self.connect()
        self.subscribe("traffic/camera/+/metrics", self._on_metrics)
        print("Cerveau démarré : Mode Priorité-Absolute Actif.")
        
        while self.running:
            time.sleep(1.0)

    def _on_metrics(self, payload):
        jid = payload["junction_id"]
        q_ns = payload["queue_ns"]   # Voitures Nord/Sud
        q_ew = payload["queue_ew"]   # Voitures Est/Ouest
        peds = payload["pedestrians"]
        
        current = self.junction_state["current_axis"]
        time_elapsed = time.time() - self.junction_state["last_switch"]
        
        # Sécurité anti-clignotement (4s minimum)
        if time_elapsed < 4.0: return

        new_command = None
        reason = ""

        # --- LOGIQUE RADICALE ---

        # 1. Gestion des PIÉTONS (Priorité absolue)
        # S'il y a des piétons et que le cycle dure depuis > 6s, on change pour les libérer
        if peds > 0 and time_elapsed > 6.0:
             # On bascule simplement l'axe pour interrompre le flux actuel
             if current == "NS": new_command = "EW_GREEN"
             else: new_command = "NS_GREEN"
             reason = "PIETON_WAITING"

        # 2. Gestion de la FAMINE (Voitures bloquées au rouge)
        # Si on n'a pas déclenché pour piétons, on regarde les voitures
        if not new_command:
            # Si je suis VERT (NS) mais vide, et qu'il y a du monde à côté (EW)
            if current == "NS":
                waiting_ew = q_ew > 0
                my_road_empty = q_ns == 0
                long_wait = time_elapsed > 10.0 # Max 10s de vert si monde en face
                
                if waiting_ew and (my_road_empty or long_wait):
                    new_command = "EW_GREEN"
                    reason = "EW_BLOCKED"
            
            # Si je suis VERT (EW) mais vide, et qu'il y a du monde à côté (NS)
            elif current == "EW":
                waiting_ns = q_ns > 0
                my_road_empty = q_ew == 0
                long_wait = time_elapsed > 10.0
                
                if waiting_ns and (my_road_empty or long_wait):
                    new_command = "NS_GREEN"
                    reason = "NS_BLOCKED"

        # --- ENVOI COMMANDE ---
        if new_command:
            # Mise à jour état interne
            target_axis = "EW" if new_command == "EW_GREEN" else "NS"
            self.junction_state["current_axis"] = target_axis
            self.junction_state["last_switch"] = time.time()
            
            print(f"SWITCH -> {new_command} [{reason}] (Wait: {time_elapsed:.1f}s | Q_NS:{q_ns} Q_EW:{q_ew})")
            self.publish(f"traffic/junction/{jid}/command", {"state": new_command})

    def stop(self):
        self.running = False
        self.disconnect()