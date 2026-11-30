import math
import random
import sys
from dataclasses import dataclass

import pygame

# ------------------------------------------------------------
# BALL ARENA 2.0 — arcade battle game
# Controls: WASD / arrows = push, SPACE = ability, P = pause
# ------------------------------------------------------------

pygame.init()
pygame.display.set_caption("Ball Arena 2.0")

WIDTH, HEIGHT = 1100, 760
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
CLOCK = pygame.time.Clock()
FPS = 60

FONT = pygame.font.SysFont("arial", 22)
SMALL = pygame.font.SysFont("arial", 16)
MEDIUM = pygame.font.SysFont("arial", 30, bold=True)
BIG = pygame.font.SysFont("arial", 54, bold=True)

BG = (13, 18, 32)
PANEL = (24, 32, 52)
PANEL_LIGHT = (33, 44, 69)
WHITE = (240, 245, 255)
MUTED = (157, 171, 198)
GREEN = (77, 220, 145)
RED = (255, 91, 105)
ARENA_BASE = pygame.Rect(60, 135, 980, 535)

COLORS = [
    (70, 175, 215), (190, 115, 255), (255, 190, 75),
    (70, 220, 220), (255, 125, 215), (220, 230, 245), (120, 230, 150)
]
COLOR_NAMES = ["Синій", "Фіолетовий", "Оранжевий", "Бірюзовий",
               "Рожевий", "Срібний", "Зелений"]

ABILITIES = {
    "turbo": {"name": "ТУРБО", "description": "Швидкість +75% на 2.5 с", "cooldown": 8.0, "short": "Прискорення"},
    "heavy": {"name": "ВАЖКИЙ УДАР", "description": "Зіткнення завдають більше шкоди на 4 с", "cooldown": 9.0, "short": "Сильні удари"},
    "shield": {"name": "ЕНЕРГОЩИТ", "description": "Захищає від шкоди 3 секунди", "cooldown": 10.0, "short": "Захист"},
    "projectile": {"name": "ЕНЕРГОСНАРЯД", "description": "Вистрілює самонавідним зарядом", "cooldown": 4.5, "short": "Дальня атака"},
    "mine": {"name": "МІНА", "description": "Пастка, яка вибухає при контакті", "cooldown": 9.0, "short": "Пастка"},
    "heal": {"name": "РЕГЕНЕРАЦІЯ", "description": "Відновлює до 24 HP", "cooldown": 12.0, "short": "Лікування"},
    "freeze": {"name": "ЗАМОРОЗКА", "description": "Сповільнює ворога на 2.5 с", "cooldown": 11.0, "short": "Сповільнення"},
    "pulse": {"name": "ІМПУЛЬС", "description": "Відкидає ворога і трохи шкодить", "cooldown": 7.5, "short": "Відштовхування"},
    "dash": {"name": "РИВОК", "description": "Різко ривком змінює напрям руху", "cooldown": 7.0, "short": "Ривок"},
    "absorb": {"name": "ПОГЛИНАННЯ", "description": "Наступний удар повертає частину HP", "cooldown": 10.0, "short": "Вампіризм"},
}
ABILITY_ORDER = list(ABILITIES.keys())
DIFFICULTIES = ["ЛЕГКА", "НОРМАЛЬНА", "ВАЖКА"]
MODES = ["КЛАСИКА", "ВИЖИВАННЯ"]


def clamp(value, low, high):
    return max(low, min(high, value))


def draw_text(surface, text, font, color, center):
    surface.blit(font.render(str(text), True, color), font.render(str(text), True, color).get_rect(center=center))


def draw_text_left(surface, text, font, color, pos):
    surface.blit(font.render(str(text), True, color), pos)


def brighten(color, amount=35):
    return tuple(min(255, c + amount) for c in color)


def draw_panel(surface, rect, color=PANEL, border=(55, 70, 103), radius=18, width=2):
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    pygame.draw.rect(surface, border, rect, width, border_radius=radius)


def draw_background(surface):
    surface.fill(BG)
    for x in range(25, WIDTH, 55):
        for y in range(20, HEIGHT, 55):
            pygame.draw.circle(surface, (25, 34, 55), (x, y), 1)


def normalized(x, y):
    length = math.hypot(x, y)
    if length < 0.0001:
        return 1.0, 0.0
    return x / length, y / length


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    color: tuple
    radius: int = 4

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        drag = max(0.0, 1.0 - 1.7 * dt)
        self.vx *= drag
        self.vy *= drag

    def draw(self, surface):
        if self.life <= 0:
            return
        r = max(1, int(self.radius * min(1.0, self.life * 3)))
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), r)


@dataclass
class FloatingText:
    x: float
    y: float
    text: str
    color: tuple
    life: float = 0.8
    max_life: float = 0.8

    def update(self, dt):
        self.y -= 34 * dt
        self.life -= dt

    def draw(self, surface):
        if self.life > 0:
            image = SMALL.render(self.text, True, self.color)
            image.set_alpha(int(255 * clamp(self.life / self.max_life, 0, 1)))
            surface.blit(image, image.get_rect(center=(int(self.x), int(self.y))))


class Ball:
    def __init__(self, x, y, color, ability, label, direction):
        self.x, self.y = float(x), float(y)
        self.color, self.ability, self.label = color, ability, label
        self.radius = 31
        self.max_hp = 100
        self.hp = 100.0
        self.base_speed = 205.0
        angle = direction + random.uniform(-0.28, 0.28)
        self.vx, self.vy = math.cos(angle) * self.base_speed, math.sin(angle) * self.base_speed
        self.cooldown = 0.0
        self.boost_timer = 0.0
        self.power_timer = 0.0
        self.shield_timer = 0.0
        self.slow_timer = 0.0
        self.ability_flash = 0.0
        self.push_cooldown = 0.0
        self.absorb_timer = 0.0
        self.damage_dealt = 0.0
        self.abilities_used = 0

    def update_timers(self, dt):
        for attr in ("cooldown", "power_timer", "shield_timer", "slow_timer",
                     "ability_flash", "push_cooldown", "absorb_timer"):
            setattr(self, attr, max(0.0, getattr(self, attr) - dt))
        self.boost_timer = max(0.0, self.boost_timer - dt)

    def update(self, dt, arena):
        move_factor = 0.55 if self.slow_timer > 0 else 1.0
        self.x += self.vx * move_factor * dt
        self.y += self.vy * move_factor * dt

        if self.x - self.radius < arena.left:
            self.x = arena.left + self.radius
            self.vx = abs(self.vx) * 0.92
        elif self.x + self.radius > arena.right:
            self.x = arena.right - self.radius
            self.vx = -abs(self.vx) * 0.92
        if self.y - self.radius < arena.top:
            self.y = arena.top + self.radius
            self.vy = abs(self.vy) * 0.92
        elif self.y + self.radius > arena.bottom:
            self.y = arena.bottom - self.radius
            self.vy = -abs(self.vy) * 0.92

        speed = math.hypot(self.vx, self.vy)
        max_speed = 390 if self.boost_timer > 0 else 315
        min_speed = 135
        if speed > max_speed:
            self.vx, self.vy = self.vx / speed * max_speed, self.vy / speed * max_speed
        elif 0 < speed < min_speed:
            self.vx, self.vy = self.vx / speed * min_speed, self.vy / speed * min_speed

    def take_damage(self, amount, attacker=None):
        if self.shield_timer > 0:
            return 0.0
        actual = min(self.hp, amount)
        self.hp = max(0.0, self.hp - actual)
        if attacker:
            attacker.damage_dealt += actual
        if self.absorb_timer > 0 and attacker is not None:
            heal = min(12.0, self.max_hp - attacker.hp)
            attacker.hp += heal
            self.absorb_timer = 0
        return actual

    def use_ability(self, opponent, projectiles, mines, particles, floating_texts):
        if self.cooldown > 0:
            return False
        ability = self.ability
        self.cooldown = ABILITIES[ability]["cooldown"]
        self.ability_flash = 0.5
        self.abilities_used += 1
        floating_texts.append(FloatingText(self.x, self.y - 44, ABILITIES[ability]["name"], self.color))

        if ability == "turbo":
            self.boost_timer = 2.5
            speed = math.hypot(self.vx, self.vy)
            if speed:
                factor = min(390, speed * 1.75) / speed
                self.vx *= factor
                self.vy *= factor
            self.spawn_particles(particles, 12, self.color, 110, 0.45, 5)

        elif ability == "heavy":
            self.power_timer = 4.0
            self.spawn_particles(particles, 9, (255, 190, 75), 90, 0.45, 5)

        elif ability == "shield":
            self.shield_timer = 3.0
            self.spawn_particles(particles, 16, (120, 220, 255), 100, 0.55, 5)

        elif ability == "projectile":
            dx, dy = opponent.x - self.x, opponent.y - self.y
            nx, ny = normalized(dx, dy)
            projectiles.append(Projectile(self, self.x + nx * (self.radius + 8),
                                        self.y + ny * (self.radius + 8), nx * 480, ny * 480, 22))
        elif ability == "mine":
            nx, ny = normalized(self.vx, self.vy)
            mines.append(Mine(self, self.x - nx * 48, self.y - ny * 48))
            self.spawn_particles(particles, 8, (255, 150, 75), 70, 0.4, 4)
        elif ability == "heal":
            healed = min(24.0, self.max_hp - self.hp)
            self.hp += healed
            floating_texts.append(FloatingText(self.x, self.y - 62, f"+{int(healed)} HP", GREEN))
            self.spawn_particles(particles, 14, GREEN, 100, 0.6, 5)
        elif ability == "freeze":
            opponent.slow_timer = 2.5
            dealt = opponent.take_damage(4, self)
            floating_texts.append(FloatingText(opponent.x, opponent.y - 42, f"-{int(dealt)}", (120, 210, 255)))
            self.spawn_particles_at(particles, opponent.x, opponent.y, 12, (130, 210, 255), 100, 0.55, 5)
        elif ability == "pulse":
            dx, dy = opponent.x - self.x, opponent.y - self.y
            nx, ny = normalized(dx, dy)
            dealt = opponent.take_damage(8, self)
            opponent.vx += nx * 260
            opponent.vy += ny * 260
            floating_texts.append(FloatingText(opponent.x, opponent.y - 44, f"-{int(dealt)}", (255, 200, 110)))
            self.spawn_particles_at(particles, (self.x + opponent.x) / 2, (self.y + opponent.y) / 2, 20, (255, 190, 90), 150, 0.5, 5)
        elif ability == "dash":
            nx, ny = normalized(self.vx, self.vy)
            self.vx += nx * 300
            self.vy += ny * 300
            self.boost_timer = 0.8
            self.spawn_particles(particles, 14, (180, 220, 255), 120, 0.45, 5)
        elif ability == "absorb":
            self.absorb_timer = 5.0
            self.spawn_particles(particles, 12, (190, 110, 255), 90, 0.55, 5)
        return True

    def spawn_particles(self, particles, count, color, spread, life, radius):
        self.spawn_particles_at(particles, self.x, self.y, count, color, spread, life, radius)

    @staticmethod
    def spawn_particles_at(particles, x, y, count, color, spread, life, radius):
        for _ in range(count):
            particles.append(Particle(x, y, random.uniform(-spread, spread),
                                    random.uniform(-spread, spread), life, color, radius))

    def draw(self, surface):
        cx, cy = int(self.x), int(self.y)
        pygame.draw.circle(surface, (5, 8, 16), (cx + 5, cy + 7), self.radius + 2)
        pygame.draw.circle(surface, brighten(self.color, 15), (cx, cy), self.radius + 2)
        pygame.draw.circle(surface, self.color, (cx, cy), self.radius - 2)
        pygame.draw.circle(surface, brighten(self.color, 55), (cx - 10, cy - 11), 8)
        pygame.draw.circle(surface, WHITE, (cx - 12, cy - 13), 3)
        if self.power_timer > 0:
            pygame.draw.circle(surface, (255, 196, 75), (cx, cy), self.radius + 8, 3)
        if self.shield_timer > 0:
            pygame.draw.circle(surface, (120, 220, 255), (cx, cy), self.radius + 12, 4)
        if self.boost_timer > 0:
            pygame.draw.circle(surface, WHITE, (cx, cy), self.radius + 5, 2)
        if self.absorb_timer > 0:
            pygame.draw.circle(surface, (200, 125, 255), (cx, cy), self.radius + 15, 2)
        surface.blit(SMALL.render(self.label, True, WHITE), SMALL.render(self.label, True, WHITE).get_rect(center=(cx, cy + self.radius + 17)))


class Projectile:
    def __init__(self, owner, x, y, vx, vy, damage):
        self.owner = owner
        self.x, self.y, self.vx, self.vy = float(x), float(y), vx, vy
        self.damage = damage
        self.radius = 9
        self.life = 2.3

    def update(self, dt, arena, target, particles, floating_texts):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        if math.hypot(self.x - target.x, self.y - target.y) < self.radius + target.radius:
            dealt = target.take_damage(self.damage, self.owner)
            floating_texts.append(FloatingText(target.x, target.y - 42, f"-{int(dealt)}", RED))
            Ball.spawn_particles_at(particles, self.x, self.y, 10, self.owner.color, 120, 0.45, 5)
            nx, ny = normalized(target.x - self.x, target.y - self.y)
            target.vx += nx * 130
            target.vy += ny * 130
            return False
        return self.life > 0 and arena.collidepoint(self.x, self.y)

    def draw(self, surface):
        pygame.draw.circle(surface, WHITE, (int(self.x), int(self.y)), self.radius + 4)
        pygame.draw.circle(surface, self.owner.color, (int(self.x), int(self.y)), self.radius)
        pygame.draw.circle(surface, WHITE, (int(self.x - 3), int(self.y - 3)), 3)


class Mine:
    def __init__(self, owner, x, y):
        self.owner = owner
        self.x, self.y = float(x), float(y)
        self.radius = 13
        self.life = 9.0
        self.pulse = 0.0

    def update(self, dt, target, particles, floating_texts):
        self.life -= dt
        self.pulse += dt * 5
        if math.hypot(self.x - target.x, self.y - target.y) < self.radius + target.radius + 5:
            dealt = target.take_damage(26, self.owner)
            floating_texts.append(FloatingText(target.x, target.y - 48, f"-{int(dealt)}", RED))
            nx, ny = normalized(target.x - self.x, target.y - self.y)
            target.vx += nx * 190
            target.vy += ny * 190
            Ball.spawn_particles_at(particles, self.x, self.y, 20, (255, 145, 75), 190, 0.65, 6)
            return False
        return self.life > 0

    def draw(self, surface):
        r = self.radius + int((math.sin(self.pulse) + 1) * 2)
        pygame.draw.circle(surface, (255, 120, 80), (int(self.x), int(self.y)), r + 4, 2)
        pygame.draw.circle(surface, (105, 43, 42), (int(self.x), int(self.y)), r)
        pygame.draw.circle(surface, (255, 190, 100), (int(self.x), int(self.y)), 4)


class Pickup:
    TYPES = {
        "heal": ("+", GREEN),
        "speed": ("»", (120, 220, 255)),
        "shield": ("S", (190, 160, 255)),
    }

    def __init__(self, x, y, kind):
        self.x, self.y, self.kind = x, y, kind
        self.radius = 17
        self.life = 10.0
        self.pulse = random.uniform(0, math.tau)

    def update(self, dt, balls, particles, texts):
        self.life -= dt
        self.pulse += dt * 4
        for ball in balls:
            if math.hypot(self.x - ball.x, self.y - ball.y) < self.radius + ball.radius:
                if self.kind == "heal":
                    amount = min(18, ball.max_hp - ball.hp)
                    ball.hp += amount
                    texts.append(FloatingText(ball.x, ball.y - 45, f"+{int(amount)} HP", GREEN))
                elif self.kind == "speed":
                    ball.boost_timer = max(ball.boost_timer, 1.8)
                    ball.vx *= 1.2
                    ball.vy *= 1.2
                    texts.append(FloatingText(ball.x, ball.y - 45, "ШВИДКІСТЬ!", (120, 220, 255)))
                else:
                    ball.shield_timer = max(ball.shield_timer, 1.8)
                    texts.append(FloatingText(ball.x, ball.y - 45, "ЩИТ!", (190, 160, 255)))
                Ball.spawn_particles_at(particles, self.x, self.y, 12, self.TYPES[self.kind][1], 100, 0.5, 5)
                return False
        return self.life > 0

    def draw(self, surface):
        label, color = self.TYPES[self.kind]
        r = self.radius + int((math.sin(self.pulse) + 1) * 2)
        pygame.draw.circle(surface, color, (int(self.x), int(self.y)), r + 5, 2)
        pygame.draw.circle(surface, (25, 35, 55), (int(self.x), int(self.y)), r)
        pygame.draw.circle(surface, color, (int(self.x), int(self.y)), r, 2)
        draw_text(surface, label, MEDIUM, color, (int(self.x), int(self.y)))


class Game:
    def __init__(self):
        self.state = "menu"
        self.selected_color = 0
        self.selected_ability = "turbo"
        self.difficulty = 1
        self.mode = 0
        self.player = self.bot = None
        self.projectiles, self.mines, self.particles = [], [], []
        self.floating_texts, self.pickups = [], []
        self.collision_timer = 0.0
        self.ai_timer = 0.65
        self.pause = False
        self.result = ""
        self.winner_color = WHITE
        self.bot_color_index = 1
        self.bot_ability = "heavy"
        self.battle_time = 0.0
        self.pickup_timer = 5.0
        self.survival_elapsed = 0.0
        self.arena = ARENA_BASE.copy()
        self.stats = {"wins": 0, "losses": 0, "draws": 0, "streak": 0, "best_streak": 0}
        self.load_stats()

    def load_stats(self):
        try:
            import json
            with open("ball_arena_stats.json", "r", encoding="utf-8") as f:
                saved = json.load(f)
            for key in self.stats:
                self.stats[key] = int(saved.get(key, self.stats[key]))
        except (OSError, ValueError, TypeError):
            pass

    def save_stats(self):
        try:
            import json
            with open("ball_arena_stats.json", "w", encoding="utf-8") as f:
                json.dump(self.stats, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def start_battle(self):
        bot_colors = [i for i in range(len(COLORS)) if i != self.selected_color]
        self.bot_color_index = random.choice(bot_colors)
        self.bot_ability = random.choice(ABILITY_ORDER)
        self.player = Ball(self.arena.left + 190, self.arena.centery, COLORS[self.selected_color], self.selected_ability, "ТЫ", 0.0)
        self.bot = Ball(self.arena.right - 190, self.arena.centery, COLORS[self.bot_color_index], self.bot_ability, "БОТ", math.pi)
        self.projectiles, self.mines, self.particles, self.floating_texts, self.pickups = [], [], [], [], []
        self.collision_timer = 0.0
        self.ai_timer = 0.65
        self.pause = False
        self.result = ""
        self.battle_time = 0.0
        self.pickup_timer = random.uniform(5, 8)
        self.survival_elapsed = 0.0
        self.arena = ARENA_BASE.copy()
        self.state = "battle"

    def add_collision_effect(self, x, y, color):
        for _ in range(14):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(45, 180)
            self.particles.append(Particle(x, y, math.cos(angle) * speed, math.sin(angle) * speed, 0.42, color, 5))

    def handle_ball_collision(self):
        a, b = self.player, self.bot
        dx, dy = b.x - a.x, b.y - a.y
        distance = math.hypot(dx, dy)
        min_distance = a.radius + b.radius
        if distance < 0.0001:
            dx, dy, distance = 1.0, 0.0, 1.0
        if distance >= min_distance:
            return
        nx, ny = dx / distance, dy / distance
        overlap = min_distance - distance
        # Separate balls before calculating the impulse, avoiding overlap lock.
        a.x -= nx * overlap * 0.5
        a.y -= ny * overlap * 0.5
        b.x += nx * overlap * 0.5
        b.y += ny * overlap * 0.5

        relx, rely = b.vx - a.vx, b.vy - a.vy
        relative_speed = relx * nx + rely * ny
        if relative_speed < 0:
            impulse = -(1.65) * relative_speed / 2
            a.vx -= impulse * nx
            a.vy -= impulse * ny
            b.vx += impulse * nx
            b.vy += impulse * ny

        if self.collision_timer <= 0 and relative_speed < -35:
            impact = abs(relative_speed)
            base_damage = clamp(4.5 + impact / 43, 4.5, 13.5)
            damage_a = base_damage * (1.8 if a.power_timer > 0 else 1.0)
            damage_b = base_damage * (1.8 if b.power_timer > 0 else 1.0)
            dealt_b = b.take_damage(damage_a, a)
            dealt_a = a.take_damage(damage_b, b)
            if dealt_b > 0:
                self.floating_texts.append(FloatingText(b.x, b.y - 43, f"-{int(dealt_b)}", RED))
            if dealt_a > 0:
                self.floating_texts.append(FloatingText(a.x, a.y - 43, f"-{int(dealt_a)}", RED))
            self.add_collision_effect((a.x + b.x) / 2, (a.y + b.y) / 2, (255, 220, 150))
            self.collision_timer = 0.32

    def bot_decision(self, dt):
        self.ai_timer -= dt
        if self.ai_timer > 0:
            return
        cadence = [1.0, 0.7, 0.48][self.difficulty]
        self.ai_timer = random.uniform(cadence * 0.8, cadence * 1.25)
        if self.bot.cooldown > 0:
            return
        distance = math.hypot(self.player.x - self.bot.x, self.player.y - self.bot.y)
        ability = self.bot.ability
        hp_ratio = self.bot.hp / self.bot.max_hp
        player_hp_ratio = self.player.hp / self.player.max_hp
        chance = [0.48, 0.72, 0.9][self.difficulty]
        use = False
        if ability == "heal":
            use = hp_ratio < [0.45, 0.65, 0.78][self.difficulty]
        elif ability == "shield":
            use = hp_ratio < 0.72 or (self.player.power_timer > 0 and distance < 300)
        elif ability == "projectile":
            use = distance > 130 or self.player.hp < 40
        elif ability == "mine":
            use = distance < 300
        elif ability == "freeze":
            use = distance < 430 and self.player.boost_timer > 0 or distance < 260
        elif ability == "turbo":
            use = distance < 420
        elif ability == "heavy":
            use = distance < 350
        elif ability == "pulse":
            use = distance < 270
        elif ability == "dash":
            use = distance > 210 and distance < 500
        elif ability == "absorb":
            use = distance < 340 and (hp_ratio < 0.9 or player_hp_ratio > hp_ratio)
        if use and random.random() < chance:
            self.bot.use_ability(self.player, self.projectiles, self.mines, self.particles, self.floating_texts)

    def spawn_pickup(self):
        kinds = ["heal", "speed", "shield"]
        kind = random.choices(kinds, weights=[0.42, 0.32, 0.26], k=1)[0]
        x = random.randint(self.arena.left + 65, self.arena.right - 65)
        y = random.randint(self.arena.top + 65, self.arena.bottom - 65)
        if min(math.hypot(x - b.x, y - b.y) for b in (self.player, self.bot)) < 115:
            return
        self.pickups.append(Pickup(x, y, kind))

    def update(self, dt):
        if self.state != "battle" or self.pause:
            return
        self.battle_time += dt
        self.collision_timer = max(0.0, self.collision_timer - dt)
        self.player.update_timers(dt)
        self.bot.update_timers(dt)
        self.player.update(dt, self.arena)
        self.bot.update(dt, self.arena)
        self.handle_ball_collision()
        self.bot_decision(dt)

        self.pickup_timer -= dt
        if self.pickup_timer <= 0 and len(self.pickups) < 2:
            self.spawn_pickup()
            self.pickup_timer = random.uniform(6.0, 9.0)

        new_projectiles = []
        for projectile in self.projectiles:
            target = self.bot if projectile.owner is self.player else self.player
            if projectile.update(dt, self.arena, target, self.particles, self.floating_texts):
                new_projectiles.append(projectile)
        self.projectiles = new_projectiles
        new_mines = []
        for mine in self.mines:
            target = self.bot if mine.owner is self.player else self.player
            if mine.update(dt, target, self.particles, self.floating_texts):
                new_mines.append(mine)
        self.mines = new_mines
        new_pickups = []
        for pickup in self.pickups:
            if pickup.update(dt, (self.player, self.bot), self.particles, self.floating_texts):
                new_pickups.append(pickup)
        self.pickups = new_pickups

        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.life > 0]
        for f in self.floating_texts:
            f.update(dt)
        self.floating_texts = [f for f in self.floating_texts if f.life > 0]

        if self.mode == 1:
            self.survival_elapsed += dt
            # Arena shrinks after 12 seconds, then continues at a gentle pace.
            if self.survival_elapsed > 12:
                shrink = 12 * dt
                self.arena.inflate(-shrink, -shrink)
                for ball in (self.player, self.bot):
                    ball.x = clamp(ball.x, self.arena.left + ball.radius, self.arena.right - ball.radius)
                    ball.y = clamp(ball.y, self.arena.top + ball.radius, self.arena.bottom - ball.radius)
                    if self.arena.width < 420 or self.arena.height < 300:
                        self.arena = ARENA_BASE.copy()
                        self.survival_elapsed = 0.0

        if self.player.hp <= 0 or self.bot.hp <= 0:
            self.finish_battle()

    def finish_battle(self):
        if self.player.hp <= 0 and self.bot.hp <= 0:
            self.result = "НІЧИЯ!"
            self.winner_color = WHITE
            self.stats["draws"] += 1
            self.stats["streak"] = 0
        elif self.bot.hp <= 0:
            self.result = "ПЕРЕМОГА!"
            self.winner_color = self.player.color
            self.stats["wins"] += 1
            self.stats["streak"] += 1
            self.stats["best_streak"] = max(self.stats["best_streak"], self.stats["streak"])
        else:
            self.result = "ПОРАЗКА"
            self.winner_color = self.bot.color
            self.stats["losses"] += 1
            self.stats["streak"] = 0
        self.save_stats()
        self.state = "result"

    def push_player(self, dx, dy):
        if self.state != "battle" or self.pause or self.player.push_cooldown > 0:
            return
        nx, ny = normalized(dx, dy)
        self.player.vx += nx * 115
        self.player.vy += ny * 115
        self.player.push_cooldown = 0.12

    def draw_health_bar(self, x, y, width, ball, align_right=False):
        pygame.draw.rect(SCREEN, (45, 54, 75), (x, y, width, 17), border_radius=8)
        fill = int(width * clamp(ball.hp / ball.max_hp, 0, 1))
        if fill > 0:
            rect = (x + width - fill, y, fill, 17) if align_right else (x, y, fill, 17)
            pygame.draw.rect(SCREEN, ball.color, rect, border_radius=8)
        pygame.draw.rect(SCREEN, (75, 88, 117), (x, y, width, 17), 2, border_radius=8)

    def draw_battle(self):
        draw_background(SCREEN)
        draw_text(SCREEN, "BALL ARENA 2.0", MEDIUM, WHITE, (WIDTH // 2, 31))
        draw_text_left(SCREEN, f"ТЫ • {ABILITIES[self.player.ability]['name']}", SMALL, self.player.color, (70, 67))
        draw_text_left(SCREEN, f"БОТ • {ABILITIES[self.bot.ability]['name']}", SMALL, self.bot.color, (WIDTH - 350, 67))
        self.draw_health_bar(70, 91, 390, self.player)
        self.draw_health_bar(WIDTH - 460, 91, 390, self.bot, True)
        draw_text(SCREEN, f"{int(self.player.hp)} / 100", SMALL, WHITE, (265, 99))
        draw_text(SCREEN, f"{int(self.bot.hp)} / 100", SMALL, WHITE, (WIDTH - 265, 99))
        pygame.draw.rect(SCREEN, (17, 25, 43), self.arena, border_radius=24)
        pygame.draw.rect(SCREEN, (66, 85, 120), self.arena, 3, border_radius=24)
        for x in range(self.arena.left + 35, self.arena.right, 55):
            pygame.draw.line(SCREEN, (24, 36, 58), (x, self.arena.top + 12), (x, self.arena.bottom - 12), 1)
        for y in range(self.arena.top + 35, self.arena.bottom, 55):
            pygame.draw.line(SCREEN, (24, 36, 58), (self.arena.left + 12, y), (self.arena.right - 12, y), 1)
        pygame.draw.circle(SCREEN, (27, 41, 65), self.arena.center, 88, 2)
        pygame.draw.line(SCREEN, (27, 41, 65), (self.arena.centerx, self.arena.top + 12), (self.arena.centerx, self.arena.bottom - 12), 2)

        for pickup in self.pickups:
            pickup.draw(SCREEN)
        for mine in self.mines:
            mine.draw(SCREEN)
        for projectile in self.projectiles:
            projectile.draw(SCREEN)
        for p in self.particles:
            p.draw(SCREEN)
        self.player.draw(SCREEN)
        self.bot.draw(SCREEN)
        for floating in self.floating_texts:
            floating.draw(SCREEN)

        ability_name = ABILITIES[self.player.ability]["name"]
        if self.player.cooldown <= 0:
            cooldown_label, cooldown_color = "ГОТОВО — SPACE", GREEN
        else:
            cooldown_label, cooldown_color = f"Перезарядка: {self.player.cooldown:.1f} с", MUTED
        draw_text(SCREEN, f"{ability_name}: {cooldown_label}", FONT, cooldown_color, (WIDTH // 2, 706))
        mode_label = "ВИЖИВАННЯ" if self.mode == 1 else "КЛАСИКА"
        draw_text(SCREEN, f"{mode_label} • {self.battle_time:.1f} сек", SMALL, MUTED, (WIDTH // 2, 680))
        draw_text(SCREEN, "WASD / стрілки — поштовх   SPACE — здібність   P — пауза", SMALL, MUTED, (WIDTH // 2, 738))
        if self.pause:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((4, 8, 18, 190))
            SCREEN.blit(overlay, (0, 0))
            draw_text(SCREEN, "ПАУЗА", BIG, WHITE, (WIDTH // 2, HEIGHT // 2 - 15))
            draw_text(SCREEN, "Натисни P, щоб продовжити • R — перезапуск • M — меню", FONT, MUTED, (WIDTH // 2, HEIGHT // 2 + 42))

    def draw_menu(self):
        draw_background(SCREEN)
        draw_text(SCREEN, "BALL ARENA 2.0", BIG, WHITE, (WIDTH // 2, 55))
        draw_text(SCREEN, "Обери колір, здібність та режим", FONT, MUTED, (WIDTH // 2, 105))
        left_panel = pygame.Rect(55, 145, 305, 480)
        right_panel = pygame.Rect(385, 145, 660, 480)
        draw_panel(SCREEN, left_panel)
        draw_panel(SCREEN, right_panel)

        draw_text(SCREEN, "ТВІЙ ШАР", MEDIUM, WHITE, (left_panel.centerx, 183))
        pygame.draw.circle(SCREEN, COLORS[self.selected_color], (left_panel.centerx, 260), 45)
        pygame.draw.circle(SCREEN, brighten(COLORS[self.selected_color], 55), (left_panel.centerx - 14, 245), 10)
        draw_text(SCREEN, COLOR_NAMES[self.selected_color], FONT, WHITE, (left_panel.centerx, 325))
        draw_text(SCREEN, "Колір:", SMALL, MUTED, (left_panel.centerx, 375))
        swatches = []
        sx, sy = left_panel.x + 40, 413
        for i, color in enumerate(COLORS):
            row, col = divmod(i, 4)
            cx, cy = sx + col * 70 + 24, sy + row * 70
            rect = pygame.Rect(cx - 23, cy - 23, 46, 46)
            swatches.append(rect)
            pygame.draw.circle(SCREEN, color, (cx, cy), 19)
            if i == self.selected_color:
                pygame.draw.circle(SCREEN, WHITE, (cx, cy), 25, 3)
        draw_text(SCREEN, f"Перемоги: {self.stats['wins']}   Серія: {self.stats['streak']}", SMALL, MUTED, (left_panel.centerx, 570))
        draw_text(SCREEN, f"Найкраща серія: {self.stats['best_streak']}", SMALL, MUTED, (left_panel.centerx, 593))

        draw_text(SCREEN, "ОБЕРИ ЗДІБНІСТЬ", MEDIUM, WHITE, (right_panel.centerx, 183))
        ability_rects = {}
        card_w, card_h = 302, 75
        for i, key in enumerate(ABILITY_ORDER):
            row, col = divmod(i, 2)
            x, y = right_panel.x + 18 + col * 318, 215 + row * 82
            rect = pygame.Rect(x, y, card_w, card_h)
            ability_rects[key] = rect
            selected = key == self.selected_ability
            draw_panel(SCREEN, rect, (47, 65, 99) if selected else (29, 39, 61),
                      COLORS[self.selected_color] if selected else (55, 70, 101), 13, 3 if selected else 1)
            draw_text_left(SCREEN, ABILITIES[key]["name"], SMALL, WHITE, (x + 12, y + 10))
            draw_text_left(SCREEN, ABILITIES[key]["description"], SMALL, MUTED, (x + 12, y + 38))

        # Difficulty and mode buttons
        draw_text(SCREEN, "Складність:", SMALL, MUTED, (right_panel.x + 95, 600))
        diff_rects = []
        for i, label in enumerate(DIFFICULTIES):
            r = pygame.Rect(right_panel.x + 160 + i * 145, 583, 125, 34)
            diff_rects.append(r)
            draw_panel(SCREEN, r, (45, 70, 105) if i == self.difficulty else (28, 39, 60),
                      GREEN if i == self.difficulty else (60, 75, 100), 9, 2)
            draw_text(SCREEN, label, SMALL, WHITE, r.center)
        mode_rects = []
        draw_text(SCREEN, "Режим:", SMALL, MUTED, (right_panel.x + 95, 638))
        for i, label in enumerate(MODES):
            r = pygame.Rect(right_panel.x + 160 + i * 220, 621, 190, 34)
            mode_rects.append(r)
            draw_panel(SCREEN, r, (45, 70, 105) if i == self.mode else (28, 39, 60),
                      GREEN if i == self.mode else (60, 75, 100), 9, 2)
            draw_text(SCREEN, label, SMALL, WHITE, r.center)

        start_button = pygame.Rect(WIDTH // 2 - 145, 665, 290, 58)
        pygame.draw.rect(SCREEN, (62, 190, 132), start_button, border_radius=18)
        pygame.draw.rect(SCREEN, (125, 245, 185), start_button, 2, border_radius=18)
        draw_text(SCREEN, "ПОЧАТИ БІЙ", MEDIUM, (8, 28, 25), start_button.center)
        self.menu_swatch_rects, self.menu_ability_rects = swatches, ability_rects
        self.menu_diff_rects, self.menu_mode_rects = diff_rects, mode_rects
        self.menu_start_rect = start_button

    def draw_result(self):
        draw_background(SCREEN)
        draw_text(SCREEN, "BALL ARENA 2.0", MEDIUM, MUTED, (WIDTH // 2, 92))
        draw_text(SCREEN, self.result, BIG, self.winner_color, (WIDTH // 2, 235))
        draw_text(SCREEN, f"Твоє HP: {int(self.player.hp)} / 100", FONT, WHITE, (WIDTH // 2, 310))
        draw_text(SCREEN, f"HP бота: {int(self.bot.hp)} / 100", FONT, WHITE, (WIDTH // 2, 350))
        draw_text(SCREEN, f"Тривалість: {self.battle_time:.1f} сек", FONT, MUTED, (WIDTH // 2, 390))
        draw_text(SCREEN, f"Нанесено шкоди: {int(self.player.damage_dealt)}", FONT, self.player.color, (WIDTH // 2, 430))
        draw_text(SCREEN, f"Використано здібностей: {self.player.abilities_used}", FONT, MUTED, (WIDTH // 2, 465))
        draw_text(SCREEN, f"Перемоги: {self.stats['wins']}   Поразки: {self.stats['losses']}   Серія: {self.stats['streak']}", SMALL, MUTED, (WIDTH // 2, 515))
        again = pygame.Rect(WIDTH // 2 - 155, 565, 310, 58)
        menu = pygame.Rect(WIDTH // 2 - 155, 640, 310, 48)
        pygame.draw.rect(SCREEN, (62, 190, 132), again, border_radius=16)
        pygame.draw.rect(SCREEN, (125, 245, 185), again, 2, border_radius=16)
        draw_text(SCREEN, "ЩЕ ОДИН БІЙ", FONT, (8, 28, 25), again.center)
        pygame.draw.rect(SCREEN, PANEL_LIGHT, menu, border_radius=14)
        pygame.draw.rect(SCREEN, (75, 91, 125), menu, 2, border_radius=14)
        draw_text(SCREEN, "У МЕНЮ", FONT, WHITE, menu.center)
        self.result_again_rect, self.result_menu_rect = again, menu

    def handle_menu_click(self, pos):
        for i, rect in enumerate(self.menu_swatch_rects):
            if rect.collidepoint(pos):
                self.selected_color = i
                return
        for key, rect in self.menu_ability_rects.items():
            if rect.collidepoint(pos):
                self.selected_ability = key
                return
        for i, rect in enumerate(self.menu_diff_rects):
            if rect.collidepoint(pos):
                self.difficulty = i
                return
        for i, rect in enumerate(self.menu_mode_rects):
            if rect.collidepoint(pos):
                self.mode = i
                return
        if self.menu_start_rect.collidepoint(pos):
            self.start_battle()

    def handle_result_click(self, pos):
        if self.result_again_rect.collidepoint(pos):
            self.start_battle()
        elif self.result_menu_rect.collidepoint(pos):
            self.state = "menu"

    def run(self):
        running = True
        while running:
            dt = min(CLOCK.tick(FPS) / 1000.0, 0.035)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if self.state == "menu":
                        if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                            self.start_battle()
                    elif self.state == "battle":
                        if event.key == pygame.K_p:
                            self.pause = not self.pause
                        elif self.pause:
                            if event.key == pygame.K_r:
                                self.start_battle()
                            elif event.key == pygame.K_m:
                                self.state = "menu"
                        elif event.key == pygame.K_SPACE:
                            self.player.use_ability(self.bot, self.projectiles, self.mines, self.particles, self.floating_texts)
                        elif not self.pause:
                            if event.key in (pygame.K_LEFT, pygame.K_a):
                                self.push_player(-1, 0)
                            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                                self.push_player(1, 0)
                            elif event.key in (pygame.K_UP, pygame.K_w):
                                self.push_player(0, -1)
                            elif event.key in (pygame.K_DOWN, pygame.K_s):
                                self.push_player(0, 1)
                    elif self.state == "result":
                        if event.key == pygame.K_RETURN:
                            self.start_battle()
                        elif event.key == pygame.K_m:
                            self.state = "menu"
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.state == "menu":
                        self.handle_menu_click(event.pos)
                    elif self.state == "result":
                        self.handle_result_click(event.pos)
            self.update(dt)
            if self.state == "menu":
                self.draw_menu()
            elif self.state == "battle":
                self.draw_battle()
            elif self.state == "result":
                self.draw_result()
            pygame.display.flip()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    Game().run()
