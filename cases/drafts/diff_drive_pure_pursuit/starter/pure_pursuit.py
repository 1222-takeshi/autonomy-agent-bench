"""Pure pursuit path tracker for a diff-drive base (candidate edits this file).

Implement `PurePursuit` as described in the case README. The current body is
a placeholder that never moves the robot.
"""
from __future__ import annotations

from sim2d import Pose


class PurePursuit:
    """Track a polyline `path` [(x, y), ...] in metres.

    command(pose) returns (v [m/s], omega [rad/s], reached).
    """

    def __init__(self, path: list[tuple[float, float]], lookahead: float = 1.0,
                 speed: float = 1.2, max_omega: float = 1.5,
                 goal_tolerance: float = 0.35) -> None:
        self.path = list(path)
        self.lookahead = lookahead
        self.speed = speed
        self.max_omega = max_omega
        self.goal_tolerance = goal_tolerance

    def command(self, pose: Pose) -> tuple[float, float, bool]:
        # TODO: implement path tracking.
        return 0.0, 0.0, False
