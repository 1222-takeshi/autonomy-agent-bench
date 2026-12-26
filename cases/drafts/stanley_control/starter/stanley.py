"""Stanley path tracker for a bicycle-model vehicle (candidate edits this file).

Implement `StanleyController` as described in the case README. The current body
is a placeholder that never moves the vehicle and validates nothing.
"""
from __future__ import annotations

from sim2d import Pose


class StanleyController:
    """Track a polyline `path` [(x, y), ...] in metres.

    command(pose, current_speed) returns (speed [m/s], steer [rad], reached).
    """

    def __init__(self, path: list[tuple[float, float]], wheelbase: float = 2.6,
                 gain: float = 1.0, softening: float = 0.5, speed: float = 2.0,
                 max_steer: float = 0.55, goal_tolerance: float = 0.35) -> None:
        self.path = list(path)
        self.wheelbase = wheelbase
        self.gain = gain
        self.softening = softening
        self.speed = speed
        self.max_steer = max_steer
        self.goal_tolerance = goal_tolerance

    def command(self, pose: Pose, current_speed: float) -> tuple[float, float, bool]:
        # TODO: implement the Stanley control law.
        return 0.0, 0.0, False
