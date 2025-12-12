import math
import random
import time
from enum import Enum
from dataclasses import dataclass
from typing import List

# --- CONSTANTES ---
WIDTH, HEIGHT = 800, 800
CENTER_X, CENTER_Y = WIDTH // 2, HEIGHT // 2
LANE_WIDTH = 40
SAFE_DIST = 50
MAX_SPEED = 4.0
ACCEL = 0.2
BRAKE = 0.4
STOP_LINE_OFFSET = 70

class LightState(Enum):
    RED = 0
    YELLOW = 1
    GREEN = 2

@dataclass
class Vector:
    x: float
    y: float
    def dist(self, other):
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)

class Entity:
    def __init__(self, x, y, speed=0):
        self.pos = Vector(x, y)
        self.speed = speed
        self.stopped_time = 0

class Pedestrian(Entity):
    def __init__(self, start_pos, target_pos, crossing_axis):
        super().__init__(start_pos.x, start_pos.y, speed=1.5)
        self.target = target_pos
        self.crossing_axis = crossing_axis # 'NS' ou 'EW'
        self.finished = False

    def update(self, green_axis, light_phase):
        should_wait = False
        
        # --- LOGIQUE SIMPLIFIÉE ---
        # "Je dois traverser l'axe X. Est-ce que l'axe X est DANGEREUX ?"
        # Dangereux = (C'est Vert pour eux) ET (Ce n'est pas Rouge)
        
        road_danger = False
        
        if self.crossing_axis == 'NS':
            # Je traverse la route verticale. Est-elle verte ?
            if green_axis == 'NS' and light_phase != LightState.RED:
                road_danger = True
                
        elif self.crossing_axis == 'EW':
            # Je traverse la route horizontale. Est-elle verte ?
            if green_axis == 'EW' and light_phase != LightState.RED:
                road_danger = True
        
        # Si la route est dangereuse, je regarde si je suis au bord
        if road_danger:
            # Calcul distance au centre de la route dangereuse
            if self.crossing_axis == 'NS':
                dist = abs(self.pos.x - CENTER_X)
            else:
                dist = abs(self.pos.y - CENTER_Y)
            
            # La route fait 40px de demi-largeur. 
            # Si je suis entre 40 et 50px du centre, je suis sur le bord -> STOP
            if 40 < dist < 55:
                should_wait = True

        if should_wait:
            pass
        else:
            # Avance
            dx = self.target.x - self.pos.x
            dy = self.target.y - self.pos.y
            dist = math.sqrt(dx*dx + dy*dy)
            if dist < 5:
                self.finished = True
            elif dist > 0:
                self.pos.x += (dx/dist) * self.speed
                self.pos.y += (dy/dist) * self.speed

class Vehicle(Entity):
    def __init__(self, lane_id, start_pos, direction):
        super().__init__(start_pos.x, start_pos.y)
        self.lane_id = lane_id
        self.direction = direction
        self.id = str(random.randint(1000, 9999))
        self.color = random.choice(["#00FFFF", "#FF00FF", "#00FF00", "#F1C40F"])

    def update_physics(self, distance_to_obstacle, light_color, dist_to_light):
        target_speed = MAX_SPEED

        # 1. FEUX
        if light_color in [LightState.RED, LightState.YELLOW]:
            if 0 < dist_to_light < 150:
                if dist_to_light < 20: target_speed = 0.0
                else: target_speed = min(target_speed, (dist_to_light / 120.0) * MAX_SPEED)

        # 2. OBSTACLES
        if distance_to_obstacle < SAFE_DIST: target_speed = 0.0
        elif distance_to_obstacle < SAFE_DIST * 2.5: target_speed = min(target_speed, MAX_SPEED * 0.4)

        # 3. PHYSIQUE
        if self.speed < target_speed: self.speed += ACCEL
        elif self.speed > target_speed: self.speed -= BRAKE
        
        if target_speed == 0 and self.speed < 0.1: self.speed = 0.0
        self.speed = max(0.0, min(self.speed, MAX_SPEED))
        
        if self.speed < 0.1: self.stopped_time += 1
        
        self.pos.x += self.direction.x * self.speed
        self.pos.y += self.direction.y * self.speed

class IntersectionModel:
    def __init__(self, is_ghost=False):
        self.vehicles = []
        self.pedestrians = []
        self.is_ghost = is_ghost
        
        self.green_axis = 'NS' 
        self.light_phase = LightState.GREEN
        self.last_switch_time = time.time()
        
        self.ghost_timer = 0
        self.ghost_cycle_duration = 600
        self.next_axis_buffer = 'EW'

    def spawn_vehicle(self, lane):
        margin = 80
        if lane == 'N': pos, dr = Vector(CENTER_X - LANE_WIDTH/2, -margin), Vector(0, 1)
        elif lane == 'S': pos, dr = Vector(CENTER_X + LANE_WIDTH/2, HEIGHT + margin), Vector(0, -1)
        elif lane == 'W': pos, dr = Vector(-margin, CENTER_Y + LANE_WIDTH/2), Vector(1, 0)
        elif lane == 'E': pos, dr = Vector(WIDTH + margin, CENTER_Y - LANE_WIDTH/2), Vector(-1, 0)
        else: return

        for v in self.vehicles:
            if v.pos.dist(pos) < 90: return 
        
        v = Vehicle(lane, pos, dr)
        v.speed = MAX_SPEED 
        self.vehicles.append(v)

    def spawn_pedestrian(self):
        offset = 60
        corners = [
            (CENTER_X - offset, CENTER_Y - offset), (CENTER_X + offset, CENTER_Y - offset),
            (CENTER_X - offset, CENTER_Y + offset), (CENTER_X + offset, CENTER_Y + offset)
        ]
        start = Vector(*random.choice(corners))
        if random.random() < 0.5:
            target = Vector(start.x, start.y + (120 if start.y < CENTER_Y else -120))
            axis = 'EW'
        else:
            target = Vector(start.x + (120 if start.x < CENTER_X else -120), start.y)
            axis = 'NS'
        self.pedestrians.append(Pedestrian(start, target, axis))

    def switch_lights(self, new_axis):
        if self.green_axis == new_axis and self.light_phase == LightState.GREEN: return
        if self.light_phase == LightState.GREEN:
            self.light_phase = LightState.YELLOW
            self.last_switch_time = time.time()
            self.next_axis_buffer = new_axis

    def _update_lights_logic(self):
        if self.light_phase == LightState.YELLOW:
            if time.time() - self.last_switch_time > 2.0:
                self.green_axis = self.next_axis_buffer
                self.light_phase = LightState.GREEN
        
        if self.is_ghost:
            self.ghost_timer += 1
            if self.ghost_timer > self.ghost_cycle_duration:
                target = 'EW' if self.green_axis == 'NS' else 'NS'
                self.switch_lights(target)
                self.ghost_timer = 0

    def step(self):
        self._update_lights_logic()
        
        margin = 150
        self.vehicles = [v for v in self.vehicles if -margin <= v.pos.x <= WIDTH+margin and -margin <= v.pos.y <= HEIGHT+margin]
        self.pedestrians = [p for p in self.pedestrians if not p.finished]

        for p in self.pedestrians:
            p.update(self.green_axis, self.light_phase)

        for v in self.vehicles:
            obstacle_dist = 9999.0
            
            # Obstacle Voiture
            for other in self.vehicles:
                if v.lane_id == other.lane_id and v != other:
                    vec = Vector(other.pos.x - v.pos.x, other.pos.y - v.pos.y)
                    dist = v.pos.dist(other.pos)
                    dot = vec.x * v.direction.x + vec.y * v.direction.y
                    if dot > 0: obstacle_dist = min(obstacle_dist, dist - 30)
            
            # Obstacle Piéton
            for ped in self.pedestrians:
                dist = v.pos.dist(ped.pos)
                if dist < 150:
                    dx = ped.pos.x - v.pos.x
                    dy = ped.pos.y - v.pos.y
                    fwd = dx * v.direction.x + dy * v.direction.y
                    side = abs(dx * v.direction.y - dy * v.direction.x)
                    # Détection piéton devant et dans la voie
                    if 0 < fwd < 100 and side < 22:
                        obstacle_dist = min(obstacle_dist, fwd - 15)

            # Feux
            dist_to_light = 9999.0
            light = LightState.GREEN
            crossed = False
            
            if v.lane_id == 'N':
                stop = CENTER_Y - STOP_LINE_OFFSET
                dist_to_light = stop - v.pos.y
                if v.pos.y > stop: crossed = True
            elif v.lane_id == 'S':
                stop = CENTER_Y + STOP_LINE_OFFSET
                dist_to_light = v.pos.y - stop
                if v.pos.y < stop: crossed = True
            elif v.lane_id == 'W':
                stop = CENTER_X - STOP_LINE_OFFSET
                dist_to_light = stop - v.pos.x
                if v.pos.x > stop: crossed = True
            elif v.lane_id == 'E':
                stop = CENTER_X + STOP_LINE_OFFSET
                dist_to_light = v.pos.x - stop
                if v.pos.x < stop: crossed = True

            my_green = (v.lane_id in ['N', 'S'] and self.green_axis == 'NS') or \
                       (v.lane_id in ['E', 'W'] and self.green_axis == 'EW')
            
            if not my_green: light = LightState.RED
            elif self.light_phase == LightState.YELLOW: light = LightState.YELLOW

            if crossed: dist_to_light = 9999.0
            if dist_to_light < 0: dist_to_light = 0

            v.update_physics(obstacle_dist, light, dist_to_light)