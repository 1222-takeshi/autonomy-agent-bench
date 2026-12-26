"""速度包絡と jerk 制約を実装する編集対象。"""
from articulated import rollout
from clearance import evaluate


def speed_profile(data):
    return {"speed_profile_mps": [0.0]*(len(data["path"])+1), "total_time_s": None,
            "violation_reasons": []}


def run(data):
    tr = rollout(data)
    geo = evaluate(data, tr)
    speed = speed_profile(data)
    return {"feasible": geo["feasible"], "max_articulation_rad": tr["max_articulation_rad"],
            "min_tractor_clearance_m": geo["min_tractor_clearance_m"],
            "min_trailer_clearance_m": geo["min_trailer_clearance_m"],
            "segment_clearance_m": geo["per_segment"], **speed}
