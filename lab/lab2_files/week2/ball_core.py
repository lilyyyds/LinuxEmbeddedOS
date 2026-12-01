"""Shared pygame physics: wall bounce and equal-mass, elastic ball collision."""
from dataclasses import dataclass
import math
import pygame

BLACK = (9, 12, 24)
BALL1 = (62, 204, 247)
BALL2 = (247, 133, 160)


@dataclass
class Ball:
    x: float
    y: float
    vx: float
    vy: float
    radius: int
    color: tuple

    def step(self, dt, width=320, top=0, bottom=240):
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x < self.radius:
            self.x, self.vx = self.radius, abs(self.vx)
        elif self.x > width - self.radius:
            self.x, self.vx = width - self.radius, -abs(self.vx)
        if self.y < top + self.radius:
            self.y, self.vy = top + self.radius, abs(self.vy)
        elif self.y > bottom - self.radius:
            self.y, self.vy = bottom - self.radius, -abs(self.vy)

    def draw(self, surface):
        pygame.draw.circle(surface, self.color, (round(self.x), round(self.y)), self.radius)
        pygame.draw.circle(surface, (245, 245, 255),
                           (round(self.x - self.radius * 0.3), round(self.y - self.radius * 0.3)),
                           max(2, self.radius // 5))


def fresh_balls(count=2):
    balls = [Ball(76, 72, 82, 30, 15, BALL1)]
    if count == 2:
        balls.append(Ball(236, 116, -63, -20, 19, BALL2))
    return balls


def collide_equal_mass(a, b):
    """Normal impulse exchange, tangential velocity preserved, separate overlap."""
    dx, dy = b.x - a.x, b.y - a.y
    dist2 = dx * dx + dy * dy
    min_dist = a.radius + b.radius
    if dist2 >= min_dist * min_dist:
        return
    if dist2 < 1e-12:
        dx, dy, dist2 = 1.0, 0.0, 1.0
    distance = math.sqrt(dist2)
    nx, ny = dx / distance, dy / distance
    overlap = min_dist - distance
    a.x -= nx * overlap / 2
    a.y -= ny * overlap / 2
    b.x += nx * overlap / 2
    b.y += ny * overlap / 2
    relative_normal = (b.vx - a.vx) * nx + (b.vy - a.vy) * ny
    if relative_normal >= 0:
        return  # already separating; avoid repeated exchange
    # equal masses and restitution 1: each gets +/- relative normal component
    a.vx += relative_normal * nx
    a.vy += relative_normal * ny
    b.vx -= relative_normal * nx
    b.vy -= relative_normal * ny


class Scene:
    def __init__(self, count=2, collision=False, bottom=240):
        self.balls = fresh_balls(count)
        self.collision = collision
        self.bottom = bottom

    def step(self, dt):
        # cap rare long frame stalls (e.g. after moving a window) to avoid tunneling
        dt = max(0.0, min(dt, 0.05))
        for ball in self.balls:
            ball.step(dt, bottom=self.bottom)
        if self.collision and len(self.balls) > 1:
            collide_equal_mass(self.balls[0], self.balls[1])

    def draw(self, screen):
        screen.fill(BLACK)
        for ball in self.balls:
            ball.draw(screen)
