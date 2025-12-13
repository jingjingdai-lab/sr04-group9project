from simulation.models import (
    WIDTH, HEIGHT,
    CENTER_X, CENTER_Y,
    CROSSWALK_OFFSET, STOP_OFFSET,
    ROAD_HALF_WIDTH, LANE_OFFSET
)

class CityRenderer:
    """
    Rendu "dashboard sombre / cyberpunk" :
    - routes + 4 passages piétons
    - véhicules + piétons
    - 2 ronds indicateurs des feux (NS / EW)
    """
    def __init__(self, canvas):
        self.canvas = canvas

        # Décor statique
        self._draw_background()

    def _draw_background(self):
        self.canvas.delete("all")

        # Fond
        self.canvas.create_rectangle(0, 0, WIDTH, HEIGHT, fill="black", outline="")

        road = "#3a3a3a"
        lane_mark = "#6f6f6f"

        # Route verticale (NS)
        self.canvas.create_rectangle(
            CENTER_X - ROAD_HALF_WIDTH, 0,
            CENTER_X + ROAD_HALF_WIDTH, HEIGHT,
            fill=road, outline=road
        )

        # Route horizontale (EW)
        self.canvas.create_rectangle(
            0, CENTER_Y - ROAD_HALF_WIDTH,
            WIDTH, CENTER_Y + ROAD_HALF_WIDTH,
            fill=road, outline=road
        )

        # Marquages de voies (petites lignes centrales optionnelles)
        # Marquage vertical
        self.canvas.create_line(CENTER_X, 0, CENTER_X, HEIGHT, fill=lane_mark, dash=(8, 10))
        # Marquage horizontal
        self.canvas.create_line(0, CENTER_Y, WIDTH, CENTER_Y, fill=lane_mark, dash=(8, 10))

        # 4 passages piétons (bandes blanches)
        # N
        self.canvas.create_rectangle(
            CENTER_X - 35, CENTER_Y - CROSSWALK_OFFSET - 3,
            CENTER_X + 35, CENTER_Y - CROSSWALK_OFFSET + 3,
            fill="white", outline="white"
        )
        # S
        self.canvas.create_rectangle(
            CENTER_X - 35, CENTER_Y + CROSSWALK_OFFSET - 3,
            CENTER_X + 35, CENTER_Y + CROSSWALK_OFFSET + 3,
            fill="white", outline="white"
        )
        # E
        self.canvas.create_rectangle(
            CENTER_X + CROSSWALK_OFFSET - 3, CENTER_Y - 35,
            CENTER_X + CROSSWALK_OFFSET + 3, CENTER_Y + 35,
            fill="white", outline="white"
        )
        # W
        self.canvas.create_rectangle(
            CENTER_X - CROSSWALK_OFFSET - 3, CENTER_Y - 35,
            CENTER_X - CROSSWALK_OFFSET + 3, CENTER_Y + 35,
            fill="white", outline="white"
        )

        # Lignes d'arrêt (légèrement visibles)
        stop_c = "#aaaaaa"
        # N stop line
        self.canvas.create_line(
            CENTER_X - ROAD_HALF_WIDTH, CENTER_Y - STOP_OFFSET,
            CENTER_X + ROAD_HALF_WIDTH, CENTER_Y - STOP_OFFSET,
            fill=stop_c
        )
        # S stop line
        self.canvas.create_line(
            CENTER_X - ROAD_HALF_WIDTH, CENTER_Y + STOP_OFFSET,
            CENTER_X + ROAD_HALF_WIDTH, CENTER_Y + STOP_OFFSET,
            fill=stop_c
        )
        # W stop line
        self.canvas.create_line(
            CENTER_X - STOP_OFFSET, CENTER_Y - ROAD_HALF_WIDTH,
            CENTER_X - STOP_OFFSET, CENTER_Y + ROAD_HALF_WIDTH,
            fill=stop_c
        )
        # E stop line
        self.canvas.create_line(
            CENTER_X + STOP_OFFSET, CENTER_Y - ROAD_HALF_WIDTH,
            CENTER_X + STOP_OFFSET, CENTER_Y + ROAD_HALF_WIDTH,
            fill=stop_c
        )

    def render(self, model):
        # Effacer seulement ce qui est dynamique
        self.canvas.delete("vehicle")
        self.canvas.delete("pedestrian")
        self.canvas.delete("lights")

        # -----------------
        # Indicateur feux : 2 ronds (NS / EW)
        # -----------------
        ns_green = (model.current_axis == "NS")
        ew_green = (model.current_axis == "EW")

        # Panneau en haut à gauche
        panel_x, panel_y = 18, 18
        self.canvas.create_rectangle(panel_x-8, panel_y-8, panel_x+120, panel_y+70,
                                     fill="#111111", outline="#222222", width=2, tag="lights")

        # Rond NS
        self.canvas.create_oval(panel_x, panel_y, panel_x+20, panel_y+20,
                                fill=("green" if ns_green else "red"),
                                outline="", tag="lights")
        self.canvas.create_text(panel_x+30, panel_y+10, text="NS", fill="white",
                                anchor="w", tag="lights")

        # Rond EW
        self.canvas.create_oval(panel_x, panel_y+30, panel_x+20, panel_y+50,
                                fill=("green" if ew_green else "red"),
                                outline="", tag="lights")
        self.canvas.create_text(panel_x+30, panel_y+40, text="EW", fill="white",
                                anchor="w", tag="lights")

        # -----------------
        # Véhicules
        # -----------------
        for v in model.vehicles:
            # Couleur selon axe (NS bleu, EW rouge)
            color = "#3498db" if v.lane_id in ("N", "S") else "#e74c3c"

            # Rectangle orienté selon direction
            if v.lane_id in ("N", "S"):
                half_w, half_h = 6, 12
            else:
                half_w, half_h = 12, 6

            x1, y1 = v.x - half_w, v.y - half_h
            x2, y2 = v.x + half_w, v.y + half_h
            self.canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline=color, tag="vehicle")

        # -----------------
        # Piétons
        # -----------------
        for p in model.pedestrians:
            r = 3
            self.canvas.create_oval(
                p.x - r, p.y - r, p.x + r, p.y + r,
                fill="#f1c40f", outline="#f1c40f", tag="pedestrian"
            )
