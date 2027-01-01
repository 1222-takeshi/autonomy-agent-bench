"""Plan, localize and control in one navigator (candidate edits this file).

Implement `Navigator` as described in the case README. The current body is a
placeholder that never moves the robot and validates nothing.
"""
from __future__ import annotations


class Navigator:
    """Drive from `config["start_pose"]` to `config["goal"]`, one step at a time."""

    def __init__(self, config: dict) -> None:
        self.config = config
        self.estimate = tuple(config["start_pose"])

    def step(self, observation: dict) -> dict:
        """Return {"v", "omega", "estimate": (x, y, theta), "done"}."""
        # TODO: update the estimate, plan around obstacles and track the plan.
        return {"v": 0.0, "omega": 0.0, "estimate": self.estimate, "done": False}
