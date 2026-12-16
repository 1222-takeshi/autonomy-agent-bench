"""Kinematic diff-drive model with speed and yaw-rate limits (read-only).

Units: metres, seconds, radians. Fixed time step; commands are clipped to the
actuator limits before integration.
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


class DiffDrive:
    """Unicycle model: forward speed v [m/s] and yaw rate omega [rad/s]."""

    def __init__(self, dt: float = 0.05, max_speed: float = 1.5,
                 max_omega: float = 1.5) -> None:
        self.dt = dt
        self.max_speed = max_speed
        self.max_omega = max_omega
        self.pose = Pose(0.0, 0.0, 0.0)

    def reset(self, pose: Pose) -> None:
        self.pose = Pose(pose.x, pose.y, wrap_angle(pose.theta))

    def step(self, v_cmd: float, omega_cmd: float) -> Pose:
        v = clip(v_cmd, -self.max_speed, self.max_speed)
        omega = clip(omega_cmd, -self.max_omega, self.max_omega)
        x, y, th = self.pose.x, self.pose.y, self.pose.theta
        if abs(omega) < 1e-9:
            dx, dy, dth = v * math.cos(th) * self.dt, v * math.sin(th) * self.dt, 0.0
        else:
            dth = omega * self.dt
            radius = v / omega
            dx = radius * (math.sin(th + dth) - math.sin(th))
            dy = radius * (math.cos(th) - math.cos(th + dth))
        self.pose = Pose(x + dx, y + dy, wrap_angle(th + dth))
        return self.pose.copy()
