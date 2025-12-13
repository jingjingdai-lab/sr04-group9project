import tkinter as tk
from tkinter import ttk
import random
from simulation.models import IntersectionModel, WIDTH, HEIGHT
from gui.renderer import CityRenderer
from iot.mqtt_clients import CameraClient, LightClient, MqttConfig

class SimulationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart City Analytics v5.0")
        # Dimensionner la fenêtre : zone de simulation + sidebar
        self.root.geometry(f"{WIDTH+350}x{HEIGHT}")
        
        # Cadre principal divisant canvas et sidebar
        self.main_frame = tk.Frame(root, bg="#2c3e50")
        self.main_frame.pack(fill="both", expand=True)
        # Canvas de simulation (zone graphique)
        self.canvas = tk.Canvas(self.main_frame, width=WIDTH, height=HEIGHT, bg="black")
        self.canvas.pack(side="left")
        # Sidebar à droite pour les contrôles et stats
        self.sidebar = tk.Frame(self.main_frame, width=350, bg="#34495e")
        self.sidebar.pack(side="right", fill="both", expand=True)
        
        # --- Initialisation des modèles de simulation ---
        self.smart_model = IntersectionModel(is_ghost=False)  # modèle avec feux intelligents (piloté par IA)
        self.ghost_model = IntersectionModel(is_ghost=True)   # modèle avec feux à minuterie fixe (baseline)
        
        self._init_ui()                # construire l'interface (contrôles + tableau de stats)
        self.renderer = CityRenderer(self.canvas)  # moteur de rendu graphique sur le canvas
        
        # --- Clients IoT (MQTT) ---
        # Client "caméra" pour envoyer des métriques depuis le carrefour J1
        self.cam = CameraClient(MqttConfig(client_id=f"cam_{random.randint(1000, 9999)}"))
        self.cam.connect()
        # Client "feu tricolore" pour recevoir les commandes du Brain sur le carrefour J1
        self.light = LightClient(MqttConfig(client_id=f"light_{random.randint(1000, 9999)}"), "J1", self._on_cmd)
        self.light.start_listening()
        
        self.running = True
        self.animate()  # démarrer la boucle d'animation principale

    def _init_ui(self):
        """Construit les éléments de l'interface utilisateur (contrôles et tableau de bord)."""
        # Style des widgets
        style = ttk.Style()
        style.theme_use('clam')
        
        # Titre de la sidebar
        tk.Label(self.sidebar, text="CONTROL ROOM", bg="#34495e", fg="#ecf0f1", font=("Impact", 18)).pack(pady=15)
        
        # --- Section Contrôles ---
        ctrl_frame = tk.LabelFrame(self.sidebar, text="Paramètres Simulation", bg="#34495e", fg="#bdc3c7")
        ctrl_frame.pack(fill="x", padx=10, pady=5)
        # Slider densité trafic (voitures)
        self.s_cars = self._make_slider(ctrl_frame, "Densité Trafic (Voitures)", min_v=1, max_v=20, default=3)
        # Slider activité piétonne
        self.s_peds = self._make_slider(ctrl_frame, "Activité Piétonne", min_v=0, max_v=10, default=2)
        
        # --- Section Statistiques ---
        stats_frame = tk.LabelFrame(self.sidebar, text="Analyse Comparative", bg="#34495e", fg="#bdc3c7")
        stats_frame.pack(fill="both", expand=True, padx=10, pady=15)
        # En-têtes de tableau
        headers = ["Métrique", "Smart (IA)", "Ghost (Timer)", "Gain"]
        for i, h in enumerate(headers):
            tk.Label(stats_frame, text=h, bg="#34495e", fg="white", font=("Arial", 9, "bold"))\
                .grid(row=0, column=i, padx=2, pady=5)
        # Lignes de métriques suivies
        metrics = ["Attente Total", "Queue Max", "Confort Piéton"]
        self.metrics_labels = {}  # pour stocker les références des labels (Smart, Ghost, Gain) par métrique
        for i, m in enumerate(metrics, start=1):
            tk.Label(stats_frame, text=m, bg="#34495e", fg="#bdc3c7", anchor="w")\
                .grid(row=i, column=0, sticky="w", padx=5)
            # Valeur Smart
            l_smart = tk.Label(stats_frame, text="0", bg="#34495e", fg="#3498db")
            l_smart.grid(row=i, column=1)
            # Valeur Ghost
            l_ghost = tk.Label(stats_frame, text="0", bg="#34495e", fg="#e74c3c")
            l_ghost.grid(row=i, column=2)
            # Gain en pourcentage
            l_gain = tk.Label(stats_frame, text="0%", bg="#34495e", fg="white")
            l_gain.grid(row=i, column=3)
            self.metrics_labels[m] = (l_smart, l_ghost, l_gain)

    def _make_slider(self, parent, title, min_v, max_v, default):
        """Création d'un slider avec un label."""
        tk.Label(parent, text=title, bg="#34495e", fg="white", font=("Arial", 8)).pack(anchor="w", padx=5)
        s = tk.Scale(parent, from_=min_v, to=max_v, orient="horizontal", bg="#34495e", fg="white", highlightthickness=0)
        s.set(default)
        s.pack(fill="x", padx=5, pady=(0, 10))
        return s

    def _on_cmd(self, cmd):
        """Callback appelé lorsqu'une commande de feu est reçue via MQTT (par LightClient)."""
        # cmd est de type "NS_GREEN" ou "EW_GREEN"
        target_axis = 'NS' if cmd == "NS_GREEN" else 'EW'
        # Appliquer le changement de feu au modèle Smart
        self.smart_model.switch_lights(target_axis)

    def _spawn(self, model):
        """Tente de créer de nouveaux véhicules/piétons en fonction des sliders de densité."""
        # Probabilités d'apparition basées sur les paramètres utilisateur
        p_car = self.s_cars.get() / 200.0  # ex: slider à 10 -> 0.05 de proba de spawn par frame
        p_ped = self.s_peds.get() / 300.0  # ex: slider à 6  -> 0.02 (ces valeurs sont empiriques)
        if random.random() < p_car:
            # Fait apparaître une voiture dans une direction aléatoire
            model.spawn_vehicle(random.choice(['N', 'S', 'E', 'W']))
        if random.random() < p_ped:
            # Fait apparaître un piéton (sur un passage piéton choisi selon l'axe actuel du modèle)
            model.spawn_pedestrian()

    def animate(self):
        """Boucle principale d'animation appelée toutes les ~16ms."""
        if not self.running:
            return  # permet d'arrêter l'animation proprement
        # Mettre à jour la simulation pour chaque monde
        self._spawn(self.smart_model)
        self._spawn(self.ghost_model)
        self.smart_model.step()
        self.ghost_model.step()
        # Envoi des métriques détaillées de temps en temps au Brain (environ 1 fois toutes les 10 frames)
        if random.random() < 0.1:
            # Calculer la longueur des files d'attente sur chaque axe pour le modèle Smart
            q_ns = len([v for v in self.smart_model.vehicles if v.lane_id in ['N', 'S'] and v.speed < 1.0])
            q_ew = len([v for v in self.smart_model.vehicles if v.lane_id in ['E', 'W'] and v.speed < 1.0])
            peds = len(self.smart_model.pedestrians)
            # Envoyer ces métriques sur MQTT via le client caméra
            self.cam.send_detailed_metrics("J1", q_ns, q_ew, peds)
        # Mise à jour des statistiques affichées (environ 1 fois toutes les 5 frames)
        if random.random() < 0.2:
            self._update_stats()
        # Rendu graphique de l'état du modèle Smart
        self.renderer.render(self.smart_model)
        # Planifier l'appel du prochain frame (~60 FPS, 16ms)
        self.root.after(16, self.animate)

    def _update_stats(self):
        """Calcule et affiche les statistiques comparatives entre Smart et Ghost."""
        # Fonction utilitaire pour calculer les stats d'un modèle donné
        def calc_stats(model):
            total_wait = sum(v.stopped_time for v in model.vehicles)
            # Taille de file "instantanée" = nb de véhicules quasi-immobiles (vitesse < 0.5)
            queue_len = len([v for v in model.vehicles if v.speed < 0.5])
            # "Confort piéton" = nombre de piétons en attente (non encore traversés, vitesse 0)
            ped_waiting = len([p for p in model.pedestrians if not p.finished and p.speed == 0])
            return total_wait, queue_len, ped_waiting

        s_wait, s_queue, s_ped = calc_stats(self.smart_model)
        g_wait, g_queue, g_ped = calc_stats(self.ghost_model)
        
        # Mettre à jour une ligne du tableau de stats
        def update_row(metric, smart_val, ghost_val, inverse=True):
            # inverse=True indique "moins c'est mieux" (on veut une réduction pour un gain positif)
            l_s, l_g, l_gain = self.metrics_labels[metric]
            l_s.config(text=str(smart_val))
            l_g.config(text=str(ghost_val))
            # Éviter division par zéro si ghost_val == 0
            denom = ghost_val if ghost_val != 0 else 1
            # Calcul du pourcentage d'amélioration (ou dégradation) du mode Smart par rapport à Ghost
            diff_percent = (ghost_val - smart_val) / denom * 100
            if not inverse:
                # Si pour cette métrique "plus c'est mieux", on inverse le calcul
                diff_percent = -diff_percent
            # Choisir la couleur (vert si Smart est meilleur, rouge si pire)
            color = "#2ecc71" if diff_percent > 0 else "#e74c3c"
            sign = "+" if diff_percent > 0 else ""
            l_gain.config(text=f"{sign}{diff_percent:.1f}%", fg=color)

        # Mettre à jour chaque métrique
        update_row("Attente Total", s_wait, g_wait)       # moins = mieux
        update_row("Queue Max", s_queue, g_queue)         # moins = mieux
        update_row("Confort Piéton", s_ped, g_ped)        # moins = mieux (moins de piétons qui attendent)
    
    def close(self):
        """Ferme proprement l'application (arrêt des boucles et déconnexion MQTT)."""
        self.running = False
        self.cam.disconnect()
        self.light.disconnect()
        self.root.destroy()
