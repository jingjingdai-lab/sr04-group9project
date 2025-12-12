import tkinter as tk
from simulation.models import IntersectionModel, LightState, WIDTH, HEIGHT, CENTER_X, CENTER_Y, LANE_WIDTH

class CityRenderer:
    def __init__(self, canvas: tk.Canvas):
        self.canvas = canvas
        self.elements = {} # Cache pour modification rapide
        self.bg_drawn = False

    def draw_background(self):
        if self.bg_drawn: return
        self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="#1e1e1e")
        
        # Routes (Gris foncé)
        road_color = "#333333"
        # NS Road
        self.canvas.create_rectangle(CENTER_X - LANE_WIDTH, 0, CENTER_X + LANE_WIDTH, HEIGHT, fill=road_color, outline="")
        # EW Road
        self.canvas.create_rectangle(0, CENTER_Y - LANE_WIDTH, WIDTH, CENTER_Y + LANE_WIDTH, fill=road_color, outline="")
        
        # Marquages (Pointillés blancs)
        dash = (20, 20)
        self.canvas.create_line(CENTER_X, 0, CENTER_X, CENTER_Y-60, fill="white", dash=dash) # N
        self.canvas.create_line(CENTER_X, CENTER_Y+60, CENTER_X, HEIGHT, fill="white", dash=dash) # S
        self.canvas.create_line(0, CENTER_Y, CENTER_X-60, CENTER_Y, fill="white", dash=dash) # W
        self.canvas.create_line(CENTER_X+60, CENTER_Y, WIDTH, CENTER_Y, fill="white", dash=dash) # E
        
        # Passages Piétons (Zebras)
        self._draw_zebra(CENTER_X, CENTER_Y - 70, vertical=False)
        self._draw_zebra(CENTER_X, CENTER_Y + 70, vertical=False)
        self._draw_zebra(CENTER_X - 70, CENTER_Y, vertical=True)
        self._draw_zebra(CENTER_X + 70, CENTER_Y, vertical=True)
        
        self.bg_drawn = True

    def _draw_zebra(self, x, y, vertical=True):
        for i in range(-30, 40, 10):
            if vertical:
                self.canvas.create_rectangle(x-3, y+i, x+3, y+i+5, fill="white")
            else:
                self.canvas.create_rectangle(x+i, y-3, x+i+5, y+3, fill="white")

    def render(self, model: IntersectionModel):
        self.draw_background()
        self.canvas.delete("dynamic") # Efface uniquement les objets mobiles

        # 1. Feux Tricolores
        self._draw_lights(model)

        # 2. Voitures
        for v in model.vehicles:
            x, y = v.pos.x, v.pos.y
            # Effet de trainée (Cyber)
            self.canvas.create_oval(x-2, y-2, x+2, y+2, fill=v.color, outline="", tags="dynamic") 
            # Corps voiture
            self.canvas.create_rectangle(x-8, y-8, x+8, y+8, fill=v.color, outline="white", tags="dynamic")

        # 3. Piétons
        for p in model.pedestrians:
            x, y = p.pos.x, p.pos.y
            self.canvas.create_oval(x-4, y-4, x+4, y+4, fill="#FFA500", outline="white", tags="dynamic")

    def _draw_lights(self, model):
        from simulation.models import LightState, CENTER_X, CENTER_Y
        
        # -- Définition des couleurs --
        # Par défaut, tout le monde est ROUGE
        color_ns = "#FF0000" # Rouge vif
        color_ew = "#FF0000"
        
        # Si l'axe actif est NS
        if model.green_axis == 'NS':
            if model.light_phase == LightState.GREEN:
                color_ns = "#00FF00" # Vert
            elif model.light_phase == LightState.YELLOW:
                color_ns = "#FFA500" # Orange
            # EW reste rouge par défaut
            
        # Si l'axe actif est EW
        elif model.green_axis == 'EW':
            if model.light_phase == LightState.GREEN:
                color_ew = "#00FF00"
            elif model.light_phase == LightState.YELLOW:
                color_ew = "#FFA500"
            # NS reste rouge par défaut

        # -- Dessin (Taille augmentée pour bien voir) --
        r = 15 # Rayon plus grand
        
        # Feux Nord et Sud (Positionnés pour être visibles)
        # Nord (à gauche de la voie entrante)
        self.canvas.create_oval(CENTER_X-50, CENTER_Y-80, CENTER_X-50+r*2, CENTER_Y-80+r*2, fill=color_ns, outline="white", width=2, tags="dynamic")
        # Sud
        self.canvas.create_oval(CENTER_X+20, CENTER_Y+50, CENTER_X+20+r*2, CENTER_Y+50+r*2, fill=color_ns, outline="white", width=2, tags="dynamic")
        
        # Feux Est et Ouest
        # Ouest
        self.canvas.create_oval(CENTER_X-80, CENTER_Y+20, CENTER_X-80+r*2, CENTER_Y+20+r*2, fill=color_ew, outline="white", width=2, tags="dynamic")
        # Est
        self.canvas.create_oval(CENTER_X+50, CENTER_Y-50, CENTER_X+50+r*2, CENTER_Y-50+r*2, fill=color_ew, outline="white", width=2, tags="dynamic")