"""Closed-loop 2D simulator and fixed step contract (read-only).

Units: metres, seconds, radians. A pose is (x, y, theta) of a disc robot, theta
counter-clockwise from +x. The navigator sees only `config` and observations;
the true pose and the disturbances stay inside `run_episode`.
"""
from __future__ import annotations

import math
import random

MAX_SPEED = 1.0      # m/s, forward only
MAX_YAW_RATE = 1.5   # rad/s
RANGE_SIGMA = 0.05   # m
BEARING_SIGMA = 0.02  # rad


def wrap_angle(angle: float) -> float:
    """Wrap an angle to [-pi, pi)."""
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def in_collision(x: float, y: float, config: dict) -> bool:
    """True if the disc touches an obstacle or crosses the outer boundary."""
    radius = config["robot_radius"]
    xmin, ymin, xmax, ymax = config["bounds"]
    if not (xmin + radius < x < xmax - radius and ymin + radius < y < ymax - radius):
        return True
    return any(math.hypot(x - clip(x, ox0, ox1), y - clip(y, oy0, oy1)) <= radius
               for ox0, oy0, ox1, oy1 in config["obstacles"])


def move(pose: tuple, speed: float, yaw_rate: float, dt: float) -> tuple:
    """Unicycle step with midpoint heading."""
    x, y, theta = pose
    mid = theta + 0.5 * yaw_rate * dt
    return (x + speed * dt * math.cos(mid), y + speed * dt * math.sin(mid),
            wrap_angle(theta + yaw_rate * dt))


def observe(pose: tuple, config: dict, rng: random.Random) -> list:
    """Noisy range and bearing to every landmark within range (no occlusion)."""
    seen = []
    for ident, (lx, ly) in enumerate(config["landmarks"]):
        dx, dy = lx - pose[0], ly - pose[1]
        distance = math.hypot(dx, dy)
        if distance <= config["sensor_range"]:
            bearing = math.atan2(dy, dx) - pose[2] + rng.gauss(0.0, BEARING_SIGMA)
            seen.append({"id": ident,
                         "range": max(0.0, distance + rng.gauss(0.0, RANGE_SIGMA)),
                         "bearing": wrap_angle(bearing)})
    return seen


def run_episode(navigator_cls, scenario: dict) -> dict:
    """Run one episode and return metrics. It applies no pass line.

    Per step: (1) observe the true pose, (2) call `step`, (3) stop if `done`,
    (4) clip the command, disturb it, move dt, (5) stop on collision.
    """
    config = scenario["config"]
    rng = random.Random(f"compound-sim-{scenario['generator_version']}-{scenario['seed']}")
    # Per-episode systematic errors of the actuators and of the odometry.
    drive_v, drive_w = rng.uniform(-0.05, 0.05), rng.uniform(-0.08, 0.08)
    drift_w = rng.uniform(-0.03, 0.03)
    odom_v, odom_w = rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04)

    navigator = navigator_cls(_copy(config))
    pose, odom = tuple(config["start_pose"]), {"v": 0.0, "omega": 0.0}
    reached = collided = done = False
    errors, travelled = [], 0.0
    for steps in range(config["max_steps"]):
        out = navigator.step({"odom": dict(odom), "landmarks": observe(pose, config, rng)})
        values = [out["v"], out["omega"], *out["estimate"]]
        if len(values) != 5 or not all(math.isfinite(v) for v in values):
            raise ValueError("navigator output must be finite v, omega and (x, y, theta)")
        errors.append(math.hypot(out["estimate"][0] - pose[0], out["estimate"][1] - pose[1]))
        if out["done"]:
            done = True
            goal = config["goal"]
            reached = math.hypot(pose[0] - goal[0], pose[1] - goal[1]) <= config["goal_tolerance"]
            break
        speed = clip(out["v"], 0.0, MAX_SPEED) * (1.0 + drive_v)
        yaw_rate = clip(out["omega"], -MAX_YAW_RATE, MAX_YAW_RATE) * (1.0 + drive_w) + drift_w
        if speed == 0.0 and out["omega"] == 0.0:
            yaw_rate = 0.0  # a stopped robot does not drift
        pose = move(pose, speed, yaw_rate, config["dt"])
        travelled += speed * config["dt"]
        odom = {"v": speed * (1.0 + odom_v) + rng.gauss(0.0, 0.01),
                "omega": yaw_rate * (1.0 + odom_w) + rng.gauss(0.0, 0.01)}
        if in_collision(pose[0], pose[1], config):
            collided = True
            break
    return {"reached": reached, "collided": collided, "done": done, "steps": steps + 1,
            "path_length_m": travelled,
            "position_error_mean_m": sum(errors) / len(errors),
            "position_error_max_m": max(errors)}


def _copy(value):
    if isinstance(value, dict):
        return {k: _copy(v) for k, v in value.items()}
    return [_copy(v) for v in value] if isinstance(value, list) else value
