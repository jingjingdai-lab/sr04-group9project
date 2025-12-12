import tkinter as tk
from tkinter import ttk
import random
from simulation.models import IntersectionModel, WIDTH, HEIGHT
from gui.render import CityRenderer
from iot.mqtt_clients import CameraClient, LightClient, MqttConfig

class SimulationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart City Dashboard - Traffic Control v4")
        self.root.geometry(f"{WIDTH+320}x{HEIGHT}") 
        
        # Layout principal
        self.main_frame = tk.Frame(root, bg="#2c3e50")
        self.main_frame.pack(fill="both", expand=True)
        
        # Zone Simulation
        self.canvas = tk.Canvas(self.main_frame, width=WIDTH, height=HEIGHT, bg="black", highlightthickness=0)
        self.canvas.pack(side="left")
        
        # Zone Dashboard (Stats)
        self.sidebar = tk.Frame(self.main_frame, width=320, bg="#34495e")
        self.sidebar.pack(side="right", fill="both", expand=True)
        
        self._setup_ui()
        
        # --- DOUBLE SIMULATION ---
        # 1. Modèle Intelligent (Piloté par le Cerveau/MQTT)
        self.smart_model = IntersectionModel(is_ghost=False)
        
        # 2. Modèle Fantôme (Cycle bête : 10s Vert / 10s Rouge) pour comparer
        self.ghost_model = IntersectionModel(is_ghost=True)
        
        self.renderer = CityRenderer(self.canvas)
        
        # Clients MQTT
        client_suffix = random.randint(1000, 9999)
        self.cam = CameraClient(MqttConfig(client_id=f"cam_{client_suffix}"))
        self.cam.connect()
        
        self.light = LightClient(
            MqttConfig(client_id=f"light_{client_suffix}"), 
            "J1", 
            self._on_server_command
        )
        self.light.start_listening()
        
        self.running = True
        self.animate()

    def _setup_ui(self):
        # Titre
        tk.Label(self.sidebar, text="DASHBOARD TRAFIC", bg="#34495e", fg="white", font=("Arial", 16, "bold")).pack(pady=20)
        
        # Sliders
        self.s_cars = self._create_slider("Densité Voitures", 1, 10, 2)
        self.s_peds = self._create_slider("Densité Piétons", 0, 10, 2)
        
        # Zone de Statistiques
        self.stats_frame = tk.LabelFrame(self.sidebar, text="Performance Temps Réel", bg="#34495e", fg="white", font=("Arial", 10, "bold"))
        self.stats_frame.pack(fill="x", padx=10, pady=20)
        
        self.lbl_smart = tk.Label(self.stats_frame, text="Smart Wait: 0", bg="#34495e", fg="#2ecc71", font=("Courier", 12))
        self.lbl_smart.pack(anchor="w", padx=10)
        
        self.lbl_ghost = tk.Label(self.stats_frame, text="Timer Wait: 0", bg="#34495e", fg="#e74c3c", font=("Courier", 12))
        self.lbl_ghost.pack(anchor="w", padx=10)
        
        self.lbl_gain = tk.Label(self.stats_frame, text="GAIN IA: 0%", bg="#34495e", fg="white", font=("Courier", 14, "bold"))
        self.lbl_gain.pack(pady=10)

    def _create_slider(self, text, min_v, max_v, default):
        frame = tk.Frame(self.sidebar, bg="#34495e")
        frame.pack(fill="x", padx=10, pady=5)
        tk.Label(frame, text=text, bg="#34495e", fg="#bdc3c7").pack(anchor="w")
        scale = tk.Scale(frame, from_=min_v, to=max_v, orient="horizontal", bg="#34495e", fg="white")
        scale.set(default)
        scale.pack(fill="x")
        return scale

    def _on_server_command(self, cmd):
        # Le serveur commande UNIQUEMENT le modèle Smart
        target = 'NS' if cmd == "NS_GREEN" else 'EW'
        self.smart_model.switch_lights(target)

    def _spawn_logic(self, model):
        # Logique de spawn identique pour les deux mondes (Fair Play)
        rate_cars = self.s_cars.get() / 100.0
        rate_peds = self.s_peds.get() / 200.0
        
        if random.random() < rate_cars:
            model.spawn_vehicle(random.choice(['N', 'S', 'E', 'W']))
        
        if random.random() < rate_peds:
            model.spawn_pedestrian()

    def animate(self):
        if not self.running: return

        # 1. Simulation des DEUX mondes en parallèle
        self._spawn_logic(self.smart_model)
        self._spawn_logic(self.ghost_model) # Le fantôme reçoit le même trafic
        
        self.smart_model.step()
        self.ghost_model.step()
        
        # 2. Télémétrie (Uniquement données Smart envoyées au Cerveau)
        if random.random() < 0.1:
            # Comptage intelligent (Files d'attente réelles)
            ns_queue = len([v for v in self.smart_model.vehicles if v.lane_id in ['N','S'] and v.speed < 1.0])
            ew_queue = len([v for v in self.smart_model.vehicles if v.lane_id in ['E','W'] and v.speed < 1.0])
            peds = len(self.smart_model.pedestrians)
            
            self.cam.send_detailed_metrics("J1", ns_queue, ew_queue, peds)

        # 3. Calcul et Affichage des Statistiques
        # On calcule le "Temps d'attente cumulé" de toutes les voitures
        wait_smart = sum(v.stopped_time for v in self.smart_model.vehicles)
        wait_ghost = sum(v.stopped_time for v in self.ghost_model.vehicles)
        
        # Eviter division par zero
        display_smart = max(1, wait_smart)
        display_ghost = max(1, wait_ghost)
        
        # Calcul du gain en pourcentage
        gain = ((display_ghost - display_smart) / display_ghost) * 100
        color_gain = "#2ecc71" if gain > 0 else "#e74c3c"
        
        self.lbl_smart.config(text=f"IA Wait  : {wait_smart}")
        self.lbl_ghost.config(text=f"Fixe Wait: {wait_ghost}")
        self.lbl_gain.config(text=f"GAIN IA: {gain:.1f}%", fg=color_gain)

        # 4. Rendu Visuel (On affiche le modèle Smart)
        self.renderer.render(self.smart_model)
        
        self.root.after(16, self.animate)

    def close(self):
        self.running = False
        self.cam.disconnect()
        self.light.disconnect()
        self.root.destroy()