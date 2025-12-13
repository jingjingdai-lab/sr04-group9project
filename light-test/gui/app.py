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
        
        self.root.geometry(f"{WIDTH+350}x{HEIGHT}")
        
        self.main_frame = tk.Frame(root, bg="#2c3e50")
        self.main_frame.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(self.main_frame, width=WIDTH, height=HEIGHT, bg="black")
        self.canvas.pack(side="left")

        self.sidebar = tk.Frame(self.main_frame, width=350, bg="#34495e")
        self.sidebar.pack(side="right", fill="both", expand=True)
        
        self.smart_model = IntersectionModel(is_ghost=False) 
        self.ghost_model = IntersectionModel(is_ghost=True)
        
        self._init_ui()    
        self.renderer = CityRenderer(self.canvas) 
        
        self.cam = CameraClient(MqttConfig(client_id=f"cam_{random.randint(1000, 9999)}"))
        self.cam.connect()
        
        self.light = LightClient(MqttConfig(client_id=f"light_{random.randint(1000, 9999)}"), "J1", self._on_cmd)
        self.light.start_listening()
        
        self.running = True
        self.animate() 

    def _init_ui(self):
        """Construit les éléments de l'interface utilisateur (contrôles et tableau de bord)."""
        style = ttk.Style()
        style.theme_use('clam')
        
        tk.Label(self.sidebar, text="CONTROL ROOM", bg="#34495e", fg="#ecf0f1", font=("Impact", 18)).pack(pady=15)
        
        ctrl_frame = tk.LabelFrame(self.sidebar, text="Paramètres Simulation", bg="#34495e", fg="#bdc3c7")
        ctrl_frame.pack(fill="x", padx=10, pady=5)

        self.s_cars = self._make_slider(ctrl_frame, "Densité Trafic (Voitures)", min_v=1, max_v=20, default=3)

        self.s_peds = self._make_slider(ctrl_frame, "Activité Piétonne", min_v=0, max_v=10, default=2)
        
        stats_frame = tk.LabelFrame(self.sidebar, text="Analyse Comparative", bg="#34495e", fg="#bdc3c7")
        stats_frame.pack(fill="both", expand=True, padx=10, pady=15)

        headers = ["Métrique", "Smart (IA)", "Ghost (Timer)", "Gain"]
        for i, h in enumerate(headers):
            tk.Label(stats_frame, text=h, bg="#34495e", fg="white", font=("Arial", 9, "bold"))\
                .grid(row=0, column=i, padx=2, pady=5)
        
        metrics = ["Attente Total", "Queue Max", "Confort Piéton"]
        self.metrics_labels = {}
        for i, m in enumerate(metrics, start=1):
            tk.Label(stats_frame, text=m, bg="#34495e", fg="#bdc3c7", anchor="w")\
                .grid(row=i, column=0, sticky="w", padx=5)

            l_smart = tk.Label(stats_frame, text="0", bg="#34495e", fg="#3498db")
            l_smart.grid(row=i, column=1)
            
            l_ghost = tk.Label(stats_frame, text="0", bg="#34495e", fg="#e74c3c")
            l_ghost.grid(row=i, column=2)
      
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
        target_axis = 'NS' if cmd == "NS_GREEN" else 'EW'
        self.smart_model.switch_lights(target_axis)

    def _spawn(self, model):
        """Tente de créer de nouveaux véhicules/piétons en fonction des sliders de densité."""

        p_car = self.s_cars.get() / 200.0 
        p_ped = self.s_peds.get() / 300.0 
        if random.random() < p_car:
            model.spawn_vehicle(random.choice(['N', 'S', 'E', 'W']))
        if random.random() < p_ped:
            model.spawn_pedestrian()

    def animate(self):
        """Boucle principale d'animation appelée toutes les ~16ms."""
        if not self.running:
            return 

        self._spawn(self.smart_model)
        self._spawn(self.ghost_model)
        self.smart_model.step()
        self.ghost_model.step()

        if random.random() < 0.1:
            q_ns = len([v for v in self.smart_model.vehicles if v.lane_id in ['N', 'S'] and v.speed < 1.0])
            q_ew = len([v for v in self.smart_model.vehicles if v.lane_id in ['E', 'W'] and v.speed < 1.0])
            peds = len(self.smart_model.pedestrians)

            self.cam.send_detailed_metrics("J1", q_ns, q_ew, peds)
        
        if random.random() < 0.2:
            self._update_stats()

        self.renderer.render(self.smart_model)

        self.root.after(16, self.animate)

    def _update_stats(self):
        """Calcule et affiche les statistiques comparatives entre Smart et Ghost."""

        def calc_stats(model):
            total_wait = sum(v.stopped_time for v in model.vehicles)

            queue_len = len([v for v in model.vehicles if v.speed < 0.5])

            ped_waiting = len([p for p in model.pedestrians if not p.finished and p.speed == 0])
            return total_wait, queue_len, ped_waiting

        s_wait, s_queue, s_ped = calc_stats(self.smart_model)
        g_wait, g_queue, g_ped = calc_stats(self.ghost_model)
        
        def update_row(metric, smart_val, ghost_val, inverse=True):

            l_s, l_g, l_gain = self.metrics_labels[metric]
            l_s.config(text=str(smart_val))
            l_g.config(text=str(ghost_val))

            denom = ghost_val if ghost_val != 0 else 1

            diff_percent = (ghost_val - smart_val) / denom * 100
            if not inverse:
                diff_percent = -diff_percent

            color = "#2ecc71" if diff_percent > 0 else "#e74c3c"
            sign = "+" if diff_percent > 0 else ""
            l_gain.config(text=f"{sign}{diff_percent:.1f}%", fg=color)

        update_row("Attente Total", s_wait, g_wait)       # moins = mieux
        update_row("Queue Max", s_queue, g_queue)         # moins = mieux
        update_row("Confort Piéton", s_ped, g_ped)        # moins = mieux (moins de piétons qui attendent)
    
    def close(self):
        """Ferme proprement l'application (arrêt des boucles et déconnexion MQTT)."""
        self.running = False
        self.cam.disconnect()
        self.light.disconnect()
        self.root.destroy()
