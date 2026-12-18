"""有限horizon最適planner。未実装ひな形。"""
from collision import blocked
from kinematics import transition


def run(data):
    """feasible、trajectory、metricsを持つdictを返す。"""
    start = data["start"]
    transition(data, start, start["lane"], start["v_idx"])
    blocked(data, [0.0, 0.0], [0.0, 0.0], 0.0, 0.0)
    return {"feasible": False, "trajectory": [], "metrics": None}
