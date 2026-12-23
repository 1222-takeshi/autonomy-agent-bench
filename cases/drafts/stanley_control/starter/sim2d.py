"""Kinematic bicycle model with steering limits (read-only).

Units: metres, seconds, radians. The pose is the centre of the REAR axle.
Fixed time step; speed, steering angle and steering rate are clipped before
integration. Speed has no acceleration limit.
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


class Bicycle:
    """Forward speed [m/s] and front steering angle [rad], positive to the left."""

    def __init__(self, dt: float = 0.05, wheelbase: float = 2.6, max_speed: float = 3.0,
                 max_steer: float = 0.55, max_steer_rate: float = 1.2) -> None:
        self.dt = dt
        self.wheelbase = wheelbase
        self.max_speed = max_speed
        self.max_steer = max_steer
        self.max_steer_rate = max_steer_rate
        self.reset(Pose(0.0, 0.0, 0.0))

    def reset(self, pose: Pose) -> None:
        self.pose = Pose(pose.x, pose.y, wrap_angle(pose.theta))
        self.speed = 0.0
        self.steer = 0.0

    def step(self, speed_cmd: float, steer_cmd: float) -> Pose:
        max_delta = self.max_steer_rate * self.dt
        steer = clip(steer_cmd, -self.max_steer, self.max_steer)
        self.steer = clip(steer, self.steer - max_delta, self.steer + max_delta)
        self.speed = clip(speed_cmd, 0.0, self.max_speed)
        dtheta = self.speed / self.wheelbase * math.tan(self.steer) * self.dt
        mid = self.pose.theta + 0.5 * dtheta
        self.pose = Pose(self.pose.x + self.speed * self.dt * math.cos(mid),
                         self.pose.y + self.speed * self.dt * math.sin(mid),
                         wrap_angle(self.pose.theta + dtheta))
        return Pose(self.pose.x, self.pose.y, self.pose.theta)
