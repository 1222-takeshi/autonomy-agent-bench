"""Performance model of a ROS 2 style callback pipeline (candidate edits this file)."""
import math


def simulate(spec):
    """Predict pipeline metrics for `spec`; see README.md for the full contract."""
    # Placeholder: analytic estimate that ignores queueing and executor contention.
    duration = spec["duration_us"]
    cost_total_us = sum(cb["cost_us"] for cb in spec["callbacks"])
    published = sum(math.ceil(duration / s["period_us"]) for s in spec["sources"])
    busy_us = cost_total_us * published
    return {
        "published_count": published,
        "completed_count": published,
        "dropped_count": 0,
        "dropped_by_callback_count": {cb["name"]: 0 for cb in spec["callbacks"]},
        "latency_mean_ms": cost_total_us / 1000.0,
        "latency_max_ms": cost_total_us / 1000.0,
        "cpu_utilization_ratio": busy_us / duration,
    }
