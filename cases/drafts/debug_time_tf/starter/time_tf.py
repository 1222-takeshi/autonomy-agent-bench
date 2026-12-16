"""Timestamped 2D pose buffer with interpolation (candidate edits this file)."""
import bisect
import math

NS_PER_S = 10 ** 9


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def stamp_to_ns(sec, nanosec):
    """Combine a (sec, nanosec) message stamp into integer nanoseconds."""
    if not (_is_int(sec) and _is_int(nanosec)):
        raise ValueError("sec and nanosec must be ints")
    if sec < 0 or not 0 <= nanosec < NS_PER_S:
        raise ValueError("sec >= 0 and 0 <= nanosec < 1e9 required")
    return int((sec + nanosec * 1e-9) * 1e9)


def normalize_angle(angle_rad):
    """Wrap to (-pi, pi]."""
    if -math.pi < angle_rad <= math.pi:
        return angle_rad
    wrapped = (angle_rad + math.pi) % (2 * math.pi) - math.pi
    return math.pi if wrapped == -math.pi else wrapped


class PoseBuffer:
    """Time-ordered (x_m, y_m, yaw_rad) samples keyed by integer nanoseconds."""

    def __init__(self, max_age_ns):
        if not _is_int(max_age_ns) or max_age_ns <= 0:
            raise ValueError("max_age_ns must be a positive int")
        self._max_age_ns = max_age_ns
        self._stamps = []
        self._poses = []

    def __len__(self):
        return len(self._stamps)

    def insert(self, stamp_ns, x_m, y_m, yaw_rad):
        if not _is_int(stamp_ns) or stamp_ns < 0:
            raise ValueError("stamp_ns must be a non-negative int")
        if not all(_is_num(v) for v in (x_m, y_m, yaw_rad)):
            raise ValueError("pose values must be finite numbers")
        pose = (float(x_m), float(y_m), normalize_angle(float(yaw_rad)))
        i = len(self._stamps)
        if i < len(self._stamps) and self._stamps[i] == stamp_ns:
            self._poses[i] = pose
        else:
            self._stamps.insert(i, stamp_ns)
            self._poses.insert(i, pose)
        cutoff = self._stamps[-1] - self._max_age_ns
        drop = bisect.bisect_left(self._stamps, cutoff)
        del self._stamps[:drop]
        del self._poses[:drop]

    def lookup(self, stamp_ns):
        if not _is_int(stamp_ns):
            raise ValueError("stamp_ns must be an int")
        stamps = self._stamps
        if not stamps or stamp_ns < stamps[0] or stamp_ns >= stamps[-1]:
            raise LookupError("stamp outside buffered interval")
        i = bisect.bisect_left(stamps, stamp_ns)
        if stamps[i] == stamp_ns:
            return self._poses[i]
        (x0, y0, a0), (x1, y1, a1) = self._poses[i - 1], self._poses[i]
        alpha = (stamp_ns - stamps[i - 1]) / (stamps[i] - stamps[i - 1])
        delta = a1 - a0
        return (x0 + (x1 - x0) * alpha, y0 + (y1 - y0) * alpha,
                normalize_angle(a0 + delta * alpha))
