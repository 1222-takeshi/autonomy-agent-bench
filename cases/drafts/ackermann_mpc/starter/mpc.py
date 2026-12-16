"""Sampling MPC path tracker for an Ackermann vehicle (candidate edits this file).

Implement `SamplingMPC.compute` (and argument validation in `__init__`) as
described in the case README. The current `compute` is a placeholder that
never moves the vehicle.
"""
from __future__ import annotations

import math

from sim2d import Pose, bicycle_advance, clip, wrap_angle


def nearest_on_path(px: float, py: float,
                    path: list[tuple[float, float]]) -> tuple[float, float, int]:
    """Return (distance, path heading, segment index) of the nearest path point."""
    best = (float("inf"), 0.0, 0)
    for i in range(len(path) - 1):
        ax, ay = path[i]
        bx, by = path[i + 1]
        dx, dy = bx - ax, by - ay
        seg2 = dx * dx + dy * dy
        t = 0.0 if seg2 == 0.0 else clip(((px - ax) * dx + (py - ay) * dy) / seg2, 0.0, 1.0)
        dist = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
        if dist < best[0]:
            best = (dist, math.atan2(dy, dx), i)
    return best


class SamplingMPC:
    """Receding-horizon controller; obstacles are (x, y, radius) circles [m]."""

    def __init__(self, path: list[tuple[float, float]], obstacles=(),
                 wheelbase: float = 2.6, dt: float = 0.05, horizon: int = 16,
                 max_speed: float = 3.0, max_steer: float = 0.55,
                 max_steer_rate: float = 1.2, goal_tolerance: float = 0.35,
                 robot_radius: float = 0.35) -> None:
        self.path = list(path)
        self.obstacles = list(obstacles)
        self.wheelbase = wheelbase
        self.dt = dt
        self.horizon = horizon
        self.max_speed = max_speed
        self.max_steer = max_steer
        self.max_steer_rate = max_steer_rate
        self.goal_tolerance = goal_tolerance
        self.robot_radius = robot_radius

    def compute(self, pose: Pose, current_steer: float) -> tuple[float, float, bool]:
        """Return (speed [m/s], steering target [rad], reached)."""
        # TODO: implement the receding-horizon search.
        return 0.0, 0.0, False
