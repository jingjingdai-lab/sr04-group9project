import time
from iot.mqtt_clients import BaseIoTClient, MqttConfig

class TrafficBrain(BaseIoTClient):
    def __init__(self):
        # Initialiser le client MQTT du Brain avec un ID unique
        super().__init__(MqttConfig(client_id="server_brain"))
        # État actuel du carrefour surveillé par le Brain
        self.junction_state = {
            "current_axis": "NS",        # Axe actuellement vert (NS par défaut au démarrage)
            "last_switch": time.time()   # Moment du dernier changement de feu
        }
        # Paramètres de pondération pour le calcul de score (tuning de l'IA)
        self.WEIGHT_CAR = 1.0    # Une voiture vaut 1 point
        self.WEIGHT_PED = 3.0    # Un piéton vaut 3 points (priorité aux piétons)
        self.WEIGHT_TIME = 0.5   # Chaque seconde d'attente ajoute 0.5 point (facteur patience)
        
        self.running = True
        
    def start(self):
        # Connexion au broker et abonnement aux métriques des caméras
        self.connect()
        self.subscribe("traffic/camera/+/metrics", self._on_metrics)
        print("Cerveau démarré : Algorithme de Score Pondéré Actif.")
        
        # Boucle principale du Brain (tourne en arrière-plan, réactions sur callbacks)
        while self.running:
            time.sleep(0.5)  # petit délai pour éviter de monopoliser le CPU inutilement

    def _calculate_score(self, queue_length, pedestrians, wait_time):
        """Calcule le score de priorité pour un axe donné."""
        # Score = (Voitures * Poids_voiture) + (Piétons * Poids_piéton) + (Temps d'attente * Poids_temps)
        # (Simplification : on considère le temps d'attente proportionnel à la durée du feu rouge courant pour cet axe)
        return (queue_length * self.WEIGHT_CAR) + \
               (pedestrians * self.WEIGHT_PED) + \
               (wait_time * self.WEIGHT_TIME)

    def _on_metrics(self, payload):
        """Callback appelé lorsqu'un message de métriques détaillées est reçu depuis une caméra."""
        # Extraire les données du message
        jid = payload["junction_id"]     # Identifiant du carrefour
        q_ns = payload["queue_ns"]       # Nombre de véhicules en file sur l'axe Nord-Sud
        q_ew = payload["queue_ew"]       # Nombre de véhicules en file sur l'axe Est-Ouest
        peds = payload["pedestrians"]    # Nombre total de piétons en attente (on suppose sur l'axe rouge actuel)
        
        current = self.junction_state["current_axis"]
        time_elapsed = time.time() - self.junction_state["last_switch"]
        
        # Sécurité : ne pas changer trop fréquemment (minimum 5s de vert)
        if time_elapsed < 5.0:
            return

        # Calculer le score de chaque axe
        # - L'axe actuellement VERT obtient un score de "maintien" (on veut éventuellement continuer à le vider)
        # - L'axe actuellement ROUGE obtient un score de "demande" (pression pour passer au vert)
        # Temps d'attente cumulé estimé: on utilise le temps écoulé du feu rouge pour l'axe rouge
        wait_ns = time_elapsed if current == "EW" else 0  # NS attend si l'axe courant est EW
        wait_ew = time_elapsed if current == "NS" else 0  # EW attend si l'axe courant est NS
        
        # Pression piétons : on suppose que tous les piétons attendent à traverser l'axe qui est vert (donc ils font pression pour l'autre axe)
        peds_ns_pressure = 0
        peds_ew_pressure = 0
        if current == "NS":
            # Si NS est vert, les piétons accumulés veulent traverser NS -> pression sur EW
            peds_ew_pressure = peds
        else:  # current == "EW"
            # Si EW est vert, les piétons veulent traverser EW -> pression sur NS
            peds_ns_pressure = peds

        # Calcul des scores pour NS et EW
        score_ns = self._calculate_score(q_ns, peds_ns_pressure, wait_ns)
        score_ew = self._calculate_score(q_ew, peds_ew_pressure, wait_ew)
        
        # Critère d'hystérésis : il faut un dépassement de X% pour changer (évite les bascules trop sensibles)
        SWITCH_THRESHOLD = 1.2  # 20% de score en plus requis
        
        new_command = None
        if current == "NS":
            # Axe NS est vert, on change vers EW seulement si score EW largement supérieur
            if score_ew > score_ns * SWITCH_THRESHOLD:
                new_command = "EW_GREEN"
            elif q_ns == 0 and score_ew > 5:
                # Cas particulier : plus personne sur NS et un minimum de demande en face
                new_command = "EW_GREEN"
        elif current == "EW":
            if score_ns > score_ew * SWITCH_THRESHOLD:
                new_command = "NS_GREEN"
            elif q_ew == 0 and score_ns > 5:
                new_command = "NS_GREEN"

        if new_command:
            # Appliquer le changement de feu décidé
            target_axis = "EW" if new_command == "EW_GREEN" else "NS"
            self.junction_state["current_axis"] = target_axis
            self.junction_state["last_switch"] = time.time()
            print(f"DECISION {new_command} | Scores -> NS: {score_ns:.1f} vs EW: {score_ew:.1f}")
            # Publier la commande sur le topic MQTT du feu de ce carrefour
            self.publish(f"traffic/junction/{jid}/command", {"state": new_command})

    def stop(self):
        """Arrête proprement le Brain."""
        self.running = False
        self.disconnect()
