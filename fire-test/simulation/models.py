import time
import random

# Dimensions de la zone de simulation (carrefour)
WIDTH = 800
HEIGHT = 800

# Coordonnées centrales du carrefour
CENTER_X = WIDTH // 2
CENTER_Y = HEIGHT // 2

# Offsets (en pixels) pour la géométrie du carrefour
CROSSWALK_OFFSET = 36   # distance du centre aux passages piétons
STOP_OFFSET = 55        # distance du centre aux lignes d'arrêt

# Offset de voie : sépare les véhicules (plus de chevauchement visuel)
LANE_OFFSET = 14        # demi-écart entre les 2 voies opposées d'un même axe

# Largeur visuelle des routes (utile aussi côté renderer)
ROAD_HALF_WIDTH = 32

# Anti-superposition (modèle simplifié)
VEHICLE_LENGTH = 26     # longueur "effective" (px) pour l'espacement longitudinal
MIN_GAP = 8             # gap minimal entre deux voitures (px)
SAFE_SPACING = VEHICLE_LENGTH + MIN_GAP


class Vehicle:
    """
    Véhicule simple.
    - lane_id : 'N','S','E','W'
    - (x,y) : position
    - speed : vitesse courante (0 si arrêté)
    - max_speed : vitesse cible
    - stopped_time : cumule les ticks passés à l'arrêt
    """
    def __init__(self, lane_id, x, y, speed=0.0):
        self.lane_id = lane_id
        self.x = x
        self.y = y
        self.speed = speed
        self.max_speed = speed
        self.stopped_time = 0


class Pedestrian:
    """
    Piéton.
    - crossing_axis : "NS" ou "EW" (route qu'il traverse)
    - (x,y) : position
    - (target_x,target_y) : destination
    - (vx,vy) : direction de déplacement (+1/-1/0)
    - speed : 0 = attend, >0 = traverse
    - finished : True quand arrivé
    """
    def __init__(self, crossing_axis, x, y, target_x, target_y, vx, vy):
        self.crossing_axis = crossing_axis
        self.x = x
        self.y = y
        self.target_x = target_x
        self.target_y = target_y
        self.vx = vx
        self.vy = vy
        self.speed = 0.0
        self.finished = False


class IntersectionModel:
    """
    Modèle de carrefour.

    current_axis :
      - "NS" => Nord/Sud vert ; Est/Ouest rouge
      - "EW" => Est/Ouest vert ; Nord/Sud rouge

    is_ghost :
      - True => cycle fixe (15s par défaut)
      - False => piloté par commande externe (MQTT via switch_lights)

    IMPORTANT :
      - Anti-superposition : les véhicules d'une même voie forment une file,
        et gardent SAFE_SPACING pixels entre eux.
    """
    def __init__(self, is_ghost: bool = False):
        self.current_axis = "NS"
        self.is_ghost = is_ghost
        self.last_switch = time.time()

        self.cycle_duration = 15 if is_ghost else None  # secondes

        self.vehicles: list[Vehicle] = []
        self.pedestrians: list[Pedestrian] = []

    # ---------------------------
    # Feux exclusifs (explicite)
    # ---------------------------
    def is_green(self, axis: str) -> bool:
        """Retourne True si l'axe demandé est vert."""
        return self.current_axis == axis

    def is_red(self, axis: str) -> bool:
        """Retourne True si l'axe demandé est rouge."""
        return self.current_axis != axis

    def switch_lights(self, axis: str):
        """Force le changement de feu (utilisé par le mode Smart)."""
        if axis in ("NS", "EW") and axis != self.current_axis:
            self.current_axis = axis
            self.last_switch = time.time()

    # ---------------------------
    # Spawn véhicules / piétons
    # ---------------------------
    def spawn_vehicle(self, lane: str):
        """
        Spawn un véhicule dans une voie réaliste (décalée).
        On sépare les flux opposés :
          - N (du haut vers bas) et S (du bas vers haut) => deux x différents
          - W (gauche vers droite) et E (droite vers gauche) => deux y différents
        """
        speed = 3.0

        if lane == "N":
            # Vient du haut et descend -> voie "gauche" de la verticale
            x = CENTER_X - LANE_OFFSET
            y = -20
        elif lane == "S":
            # Vient du bas et monte -> voie "droite" de la verticale
            x = CENTER_X + LANE_OFFSET
            y = HEIGHT + 20
        elif lane == "W":
            # Vient de gauche et va vers la droite -> voie "bas" de l'horizontale
            x = -20
            y = CENTER_Y + LANE_OFFSET
        elif lane == "E":
            # Vient de droite et va vers la gauche -> voie "haut" de l'horizontale
            x = WIDTH + 20
            y = CENTER_Y - LANE_OFFSET
        else:
            return

        self.vehicles.append(Vehicle(lane, x, y, speed))

    def spawn_pedestrian(self):
        """
        Spawn un piéton sur un des 4 passages N/S/E/W.
        - N et S traversent la route NS (mouvement horizontal)
        - E et W traversent la route EW (mouvement vertical)

        Règle :
          Le piéton ne traverse que lorsque l'axe qu'il traverse est ROUGE pour les voitures.
        """
        choice = random.choice(["N", "S", "E", "W"])

        if choice == "N":
            # Passage N : au-dessus -> traverse NS, droite -> gauche
            y = CENTER_Y - CROSSWALK_OFFSET
            x = CENTER_X + STOP_OFFSET
            target_x = CENTER_X - STOP_OFFSET
            target_y = y
            ped = Pedestrian("NS", x, y, target_x, target_y, vx=-1, vy=0)

        elif choice == "S":
            # Passage S : en-dessous -> traverse NS, gauche -> droite
            y = CENTER_Y + CROSSWALK_OFFSET
            x = CENTER_X - STOP_OFFSET
            target_x = CENTER_X + STOP_OFFSET
            target_y = y
            ped = Pedestrian("NS", x, y, target_x, target_y, vx=+1, vy=0)

        elif choice == "E":
            # Passage E : à droite -> traverse EW, bas -> haut
            x = CENTER_X + CROSSWALK_OFFSET
            y = CENTER_Y + STOP_OFFSET
            target_x = x
            target_y = CENTER_Y - STOP_OFFSET
            ped = Pedestrian("EW", x, y, target_x, target_y, vx=0, vy=-1)

        else:  # "W"
            # Passage W : à gauche -> traverse EW, haut -> bas
            x = CENTER_X - CROSSWALK_OFFSET
            y = CENTER_Y - STOP_OFFSET
            target_x = x
            target_y = CENTER_Y + STOP_OFFSET
            ped = Pedestrian("EW", x, y, target_x, target_y, vx=0, vy=+1)

        self.pedestrians.append(ped)

    # ---------------------------
    # Mécanique véhicule : anti-superposition
    # ---------------------------
    def _lane_direction(self, lane_id: str):
        """
        Retourne :
          - axis : "NS" ou "EW"
          - dir  : +1 si la coordonnée (y ou x) augmente, -1 sinon
          - stop_line : position de la ligne d'arrêt (sur l'axe de déplacement)
        """
        if lane_id == "N":
            return "NS", +1, (CENTER_Y - STOP_OFFSET)
        if lane_id == "S":
            return "NS", -1, (CENTER_Y + STOP_OFFSET)
        if lane_id == "W":
            return "EW", +1, (CENTER_X - STOP_OFFSET)
        if lane_id == "E":
            return "EW", -1, (CENTER_X + STOP_OFFSET)
        raise ValueError("lane_id invalide")

    def _pos_along_lane(self, v: Vehicle) -> float:
        """Position longitudinale (y pour N/S, x pour E/W)."""
        return v.y if v.lane_id in ("N", "S") else v.x

    def _set_pos_along_lane(self, v: Vehicle, new_pos: float):
        """Met à jour y (N/S) ou x (E/W)."""
        if v.lane_id in ("N", "S"):
            v.y = new_pos
        else:
            v.x = new_pos

    def _is_in_intersection(self, v: Vehicle, stop_line: float, dir_sign: int) -> bool:
        """
        Détermine si la voiture est déjà engagée (après la ligne d'arrêt).
        Si engagée, elle continue même si feu passe au rouge.
        """
        pos = self._pos_along_lane(v)
        if dir_sign == +1:
            return pos > stop_line
        return pos < stop_line

    def _sorted_lane(self, lane_id: str) -> list[Vehicle]:
        """
        Trie les véhicules d'une voie "du premier au dernier" (front -> back).
        - dir +1 : le front a la plus grande position (plus proche de sortir)
        - dir -1 : le front a la plus petite position
        """
        lane = [v for v in self.vehicles if v.lane_id == lane_id]
        _, dir_sign, _ = self._lane_direction(lane_id)
        if dir_sign == +1:
            lane.sort(key=lambda v: self._pos_along_lane(v), reverse=True)
        else:
            lane.sort(key=lambda v: self._pos_along_lane(v))
        return lane

    def _apply_following(self, lane_id: str):
        """
        Met à jour tous les véhicules d'une voie lane_id en respectant :
          - feux rouges + ligne d'arrêt
          - évacuation si déjà engagé
          - anti-superposition : maintien d'une distance SAFE_SPACING au véhicule devant
        """
        lane = self._sorted_lane(lane_id)
        if not lane:
            return

        axis, dir_sign, stop_line = self._lane_direction(lane_id)

        # Le feu est-il vert pour cette voie ?
        axis_is_green = self.is_green(axis)

        leader_new_pos = None  # position du véhicule "devant" après update

        for idx, v in enumerate(lane):
            pos = self._pos_along_lane(v)
            in_intersection = self._is_in_intersection(v, stop_line, dir_sign)

            # 1) Déterminer vitesse souhaitée par feu
            if axis_is_green or in_intersection:
                desired_speed = v.max_speed
            else:
                # feu rouge et pas engagé : on peut avancer jusqu'à stop_line, puis stop
                desired_speed = v.max_speed

            # 2) Mouvement intentionnel (sans collision)
            intended_pos = pos + dir_sign * desired_speed

            # Si feu rouge et pas engagé, on ne dépasse pas la ligne d'arrêt
            if (not axis_is_green) and (not in_intersection):
                if dir_sign == +1:
                    # ex N: y augmente, stop_line est une limite max
                    intended_pos = min(intended_pos, stop_line)
                else:
                    # ex S: y diminue, stop_line est une limite min
                    intended_pos = max(intended_pos, stop_line)

            # 3) Anti-superposition : contrainte par le véhicule devant (leader)
            if leader_new_pos is not None:
                if dir_sign == +1:
                    # Il faut rester <= leader - SAFE_SPACING
                    intended_pos = min(intended_pos, leader_new_pos - SAFE_SPACING)
                else:
                    # Il faut rester >= leader + SAFE_SPACING
                    intended_pos = max(intended_pos, leader_new_pos + SAFE_SPACING)

            # 4) Appliquer mouvement (et vitesse réelle)
            new_pos = intended_pos
            delta = abs(new_pos - pos)

            if delta < 1e-6:
                v.speed = 0.0
                v.stopped_time += 1
            else:
                # vitesse réelle (peut être < max_speed si contrainte par espacement)
                v.speed = min(v.max_speed, delta)

            self._set_pos_along_lane(v, new_pos)

            # 5) Ce véhicule devient le leader pour celui derrière
            leader_new_pos = new_pos

    # ---------------------------
    # Step simulation
    # ---------------------------
    def step(self):
        """Met à jour la simulation d'un tick."""
        now = time.time()

        # Mode Ghost : alternance fixe
        if self.is_ghost and self.cycle_duration is not None:
            if now - self.last_switch >= self.cycle_duration:
                self.current_axis = "EW" if self.current_axis == "NS" else "NS"
                self.last_switch = now

        # ---- Véhicules : mise à jour par voie (anti-superposition) ----
        # On met à jour chaque voie séparément, du "front" vers le "back" => file correcte
        for lane_id in ("N", "S", "E", "W"):
            self._apply_following(lane_id)

        # Suppression véhicules sortis du canvas
        vehicles_to_remove = []
        for v in self.vehicles:
            if v.lane_id == "N" and v.y > HEIGHT + 60:
                vehicles_to_remove.append(v)
            elif v.lane_id == "S" and v.y < -60:
                vehicles_to_remove.append(v)
            elif v.lane_id == "E" and v.x < -60:
                vehicles_to_remove.append(v)
            elif v.lane_id == "W" and v.x > WIDTH + 60:
                vehicles_to_remove.append(v)

        for v in vehicles_to_remove:
            if v in self.vehicles:
                self.vehicles.remove(v)

        # ---- Piétons ----
        pedestrians_to_remove = []
        for p in self.pedestrians:
            if p.finished:
                pedestrians_to_remove.append(p)
                continue

            # Démarre uniquement quand la route qu'il traverse est rouge (voitures arrêtées)
            if p.speed == 0:
                if self.is_red(p.crossing_axis):
                    p.speed = 1.0

            if p.speed > 0:
                p.x += p.vx * p.speed
                p.y += p.vy * p.speed

                # Arrivé à destination ?
                arrived = False
                if p.vx != 0:
                    arrived = (p.vx > 0 and p.x >= p.target_x) or (p.vx < 0 and p.x <= p.target_x)
                elif p.vy != 0:
                    arrived = (p.vy > 0 and p.y >= p.target_y) or (p.vy < 0 and p.y <= p.target_y)

                if arrived:
                    p.finished = True

        for p in pedestrians_to_remove:
            if p in self.pedestrians:
                self.pedestrians.remove(p)
