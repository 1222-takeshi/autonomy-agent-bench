"""Kinematic bicycle (Ackermann) model with actuator limits (read-only).

Units: metres, seconds, radians. Fixed time step; speed, steering angle and
steering rate are clipped before integration.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


def wrap_angle(angle: float) -> float:
    """Wrap an angle to [-pi, pi)."""
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


@dataclass
class Pose:
    x: float
    y: float
    theta: float = 0.0

    def copy(self) -> "Pose":
        return Pose(self.x, self.y, self.theta)


def bicycle_advance(pose: Pose, speed: float, steer: float, wheelbase: float,
                    dt: float) -> Pose:
    """Midpoint integration of a kinematic bicycle model."""
    dtheta = speed / wheelbase * math.tan(steer) * dt
    mid_theta = pose.theta + 0.5 * dtheta
    return Pose(
        pose.x + speed * dt * math.cos(mid_theta),
        pose.y + speed * dt * math.sin(mid_theta),
        wrap_angle(pose.theta + dtheta),
    )


class Ackermann:
    """Kinematic bicycle: speed [m/s], steering angle [rad] with a rate limit."""

    def __init__(self, dt: float = 0.05, wheelbase: float = 2.6,
                 max_speed: float = 4.0, max_steer: float = 0.55,
                 max_steer_rate: float = 1.2) -> None:
        self.dt = dt
        self.wheelbase = wheelbase
        self.max_speed = max_speed
        self.max_steer = max_steer
        self.max_steer_rate = max_steer_rate
        self.pose = Pose(0.0, 0.0, 0.0)
        self.speed = 0.0
        self.steer = 0.0

    def reset(self, pose: Pose) -> None:
        self.pose = Pose(pose.x, pose.y, wrap_angle(pose.theta))
        self.speed = 0.0
        self.steer = 0.0

    def step(self, speed_cmd: float, steer_cmd: float) -> Pose:
        speed = clip(speed_cmd, -self.max_speed, self.max_speed)
        steer = clip(steer_cmd, -self.max_steer, self.max_steer)
        max_delta = self.max_steer_rate * self.dt
        steer = clip(steer, self.steer - max_delta, self.steer + max_delta)
        self.speed, self.steer = speed, steer
        self.pose = bicycle_advance(self.pose, speed, steer, self.wheelbase, self.dt)
        return self.pose.copy()
