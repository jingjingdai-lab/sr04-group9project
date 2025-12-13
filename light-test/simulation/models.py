import time
import random

WIDTH = 800
HEIGHT = 800

CENTER_X = WIDTH // 2
CENTER_Y = HEIGHT // 2

CROSSWALK_OFFSET = 36
STOP_OFFSET = 55
LANE_OFFSET = 14
ROAD_HALF_WIDTH = 32

VEHICLE_LENGTH = 26
MIN_GAP = 8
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
    - crossing_axis : "NS" ou "EW"
    - (x,y) : position
    - (target_x,target_y) : destination
    - (vx,vy) : direction de déplacement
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
      - "NS" => Nord/Sud vert
      - "EW" => Est/Ouest vert

    is_ghost :
      - True => cycle fixe
      - False => piloté par commande externe

    Anti-superposition :
      Les véhicules d'une même voie forment une file
      et gardent SAFE_SPACING pixels entre eux.
    """
    def __init__(self, is_ghost: bool = False):
        self.current_axis = "NS"
        self.is_ghost = is_ghost
        self.last_switch = time.time()

        self.cycle_duration = 15 if is_ghost else None

        self.vehicles: list[Vehicle] = []
        self.pedestrians: list[Pedestrian] = []

    def is_green(self, axis: str) -> bool:
        """Retourne True si l'axe demandé est vert."""
        return self.current_axis == axis

    def is_red(self, axis: str) -> bool:
        """Retourne True si l'axe demandé est rouge."""
        return self.current_axis != axis

    def switch_lights(self, axis: str):
        """Force le changement de feu."""
        if axis in ("NS", "EW") and axis != self.current_axis:
            self.current_axis = axis
            self.last_switch = time.time()

    def spawn_vehicle(self, lane: str):
        """
        Spawn un véhicule dans une voie réaliste décalée.
        """
        speed = 3.0

        if lane == "N":
            x = CENTER_X - LANE_OFFSET
            y = -20
        elif lane == "S":
            x = CENTER_X + LANE_OFFSET
            y = HEIGHT + 20
        elif lane == "W":
            x = -20
            y = CENTER_Y + LANE_OFFSET
        elif lane == "E":
            x = WIDTH + 20
            y = CENTER_Y - LANE_OFFSET
        else:
            return

        self.vehicles.append(Vehicle(lane, x, y, speed))

    def spawn_pedestrian(self):
        """
        Spawn un piéton sur un passage piéton.
        Le piéton traverse uniquement quand l'axe est rouge pour les voitures.
        """
        choice = random.choice(["N", "S", "E", "W"])

        if choice == "N":
            y = CENTER_Y - CROSSWALK_OFFSET
            x = CENTER_X + STOP_OFFSET
            ped = Pedestrian("NS", x, y, CENTER_X - STOP_OFFSET, y, -1, 0)

        elif choice == "S":
            y = CENTER_Y + CROSSWALK_OFFSET
            x = CENTER_X - STOP_OFFSET
            ped = Pedestrian("NS", x, y, CENTER_X + STOP_OFFSET, y, 1, 0)

        elif choice == "E":
            x = CENTER_X + CROSSWALK_OFFSET
            y = CENTER_Y + STOP_OFFSET
            ped = Pedestrian("EW", x, y, x, CENTER_Y - STOP_OFFSET, 0, -1)

        else:
            x = CENTER_X - CROSSWALK_OFFSET
            y = CENTER_Y - STOP_OFFSET
            ped = Pedestrian("EW", x, y, x, CENTER_Y + STOP_OFFSET, 0, 1)

        self.pedestrians.append(ped)

    def _lane_direction(self, lane_id: str):
        """
        Retourne l'axe, la direction et la ligne d'arrêt.
        """
        if lane_id == "N":
            return "NS", +1, CENTER_Y - STOP_OFFSET
        if lane_id == "S":
            return "NS", -1, CENTER_Y + STOP_OFFSET
        if lane_id == "W":
            return "EW", +1, CENTER_X - STOP_OFFSET
        if lane_id == "E":
            return "EW", -1, CENTER_X + STOP_OFFSET
        raise ValueError("lane_id invalide")

    def _pos_along_lane(self, v: Vehicle) -> float:
        """Position longitudinale du véhicule."""
        return v.y if v.lane_id in ("N", "S") else v.x

    def _set_pos_along_lane(self, v: Vehicle, new_pos: float):
        """Met à jour la position longitudinale."""
        if v.lane_id in ("N", "S"):
            v.y = new_pos
        else:
            v.x = new_pos

    def _is_in_intersection(self, v: Vehicle, stop_line: float, dir_sign: int) -> bool:
        """
        Détermine si le véhicule a dépassé la ligne d'arrêt.
        """
        pos = self._pos_along_lane(v)
        return pos > stop_line if dir_sign == 1 else pos < stop_line

    def _sorted_lane(self, lane_id: str) -> list[Vehicle]:
        """
        Trie les véhicules d'une voie du front vers l'arrière.
        """
        lane = [v for v in self.vehicles if v.lane_id == lane_id]
        _, dir_sign, _ = self._lane_direction(lane_id)
        lane.sort(key=lambda v: self._pos_along_lane(v), reverse=(dir_sign == 1))
        return lane

    def _apply_following(self, lane_id: str):
        """
        Applique les règles de déplacement et d'espacement sur une voie.
        """
        lane = self._sorted_lane(lane_id)
        if not lane:
            return

        axis, dir_sign, stop_line = self._lane_direction(lane_id)
        axis_is_green = self.is_green(axis)

        leader_new_pos = None

        for v in lane:
            pos = self._pos_along_lane(v)
            in_intersection = self._is_in_intersection(v, stop_line, dir_sign)

            desired_speed = v.max_speed if axis_is_green or in_intersection else v.max_speed
            intended_pos = pos + dir_sign * desired_speed

            if not axis_is_green and not in_intersection:
                intended_pos = min(intended_pos, stop_line) if dir_sign == 1 else max(intended_pos, stop_line)

            if leader_new_pos is not None:
                intended_pos = min(intended_pos, leader_new_pos - SAFE_SPACING) if dir_sign == 1 else max(intended_pos, leader_new_pos + SAFE_SPACING)

            delta = abs(intended_pos - pos)

            if delta < 1e-6:
                v.speed = 0.0
                v.stopped_time += 1
            else:
                v.speed = min(v.max_speed, delta)

            self._set_pos_along_lane(v, intended_pos)
            leader_new_pos = intended_pos

    def step(self):
        """Met à jour la simulation d'un tick."""
        now = time.time()

        if self.is_ghost and self.cycle_duration and now - self.last_switch >= self.cycle_duration:
            self.current_axis = "EW" if self.current_axis == "NS" else "NS"
            self.last_switch = now

        for lane_id in ("N", "S", "E", "W"):
            self._apply_following(lane_id)

        self.vehicles = [
            v for v in self.vehicles
            if not (
                (v.lane_id == "N" and v.y > HEIGHT + 60) or
                (v.lane_id == "S" and v.y < -60) or
                (v.lane_id == "E" and v.x < -60) or
                (v.lane_id == "W" and v.x > WIDTH + 60)
            )
        ]

        for p in self.pedestrians[:]:
            if p.finished:
                self.pedestrians.remove(p)
                continue

            if p.speed == 0 and self.is_red(p.crossing_axis):
                p.speed = 1.0

            if p.speed > 0:
                p.x += p.vx * p.speed
                p.y += p.vy * p.speed

                arrived = (
                    (p.vx > 0 and p.x >= p.target_x) or
                    (p.vx < 0 and p.x <= p.target_x) or
                    (p.vy > 0 and p.y >= p.target_y) or
                    (p.vy < 0 and p.y <= p.target_y)
                )

                if arrived:
                    p.finished = True
