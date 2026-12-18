"""Rigid-body frame transforms, ZYX Euler, radians, metres (candidate edits this file)."""
import math

_KEYS = ("x", "y", "z", "yaw", "pitch", "roll")


def _check_pose(pose):
    for key in _KEYS:
        value = pose[key]  # KeyError is a ValueError-class problem below
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise ValueError(f"pose[{key!r}] must be finite")


def _matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _matvec(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def _transpose(m):
    return [[m[j][i] for j in range(3)] for i in range(3)]


def rotation_zyx(yaw, pitch, roll):
    """R = Rz(yaw) @ Ry(pitch) @ Rx(roll); maps child-frame vectors to parent."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    return [
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr + cy * sr],
        [-sp, cp * sr, cp * cr],
    ]


def pose_to_transform(pose):
    try:
        _check_pose(pose)
    except KeyError as exc:
        raise ValueError(f"missing pose field {exc}") from None
    rot = rotation_zyx(pose["yaw"], pose["pitch"], pose["roll"])
    return rot, [float(pose["x"]), float(pose["y"]), float(pose["z"])]


def compose(outer, inner):
    """Transform equal to applying `inner` first, then `outer`."""
    r_o, t_o = outer
    r_i, t_i = inner
    rot = _matmul(r_o, r_i)
    shifted = _matvec(r_i, t_o)
    return rot, [shifted[i] + t_i[i] for i in range(3)]


def invert(transform):
    rot, trans = transform
    rot_t = _transpose(rot)
    return rot_t, [-v for v in trans]


def _check_points(points):
    out = []
    for p in points:
        if len(p) != 3 or any(isinstance(v, bool) or not isinstance(v, (int, float))
                              or not math.isfinite(v) for v in p):
            raise ValueError("each point must be three finite numbers")
        out.append(p)
    return out


def apply(transform, points):
    rot, trans = transform
    return [[a + b for a, b in zip(_matvec(rot, p), trans)] for p in _check_points(points)]


def sensor_to_world(points_sensor_m, body_in_world, sensor_in_body):
    t_ws = compose(pose_to_transform(body_in_world), pose_to_transform(sensor_in_body))
    return apply(t_ws, points_sensor_m)


def world_to_sensor(points_world_m, body_in_world, sensor_in_body):
    t_ws = compose(pose_to_transform(body_in_world), pose_to_transform(sensor_in_body))
    return apply(invert(t_ws), points_world_m)
