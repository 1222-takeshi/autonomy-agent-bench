"""固定lag再生。runは戻り値の形だけを満たす未実装ひな形。"""
from ekf import predict


def run(data):
    """到着順入力を処理し、最終状態とcommitted checkpointを返す。"""
    initial = data["initial"]
    x, p, _ = predict(initial["state"], initial["covariance"], initial["control"], 0, data["process_noise"])
    checkpoint = {"t_ns": initial["t_ns"], "state": x, "covariance": p, "control": list(initial["control"])}
    return {"t_ns": initial["t_ns"], "state": x, "covariance": p, "checkpoint": checkpoint,
            "watermark_ns": initial["t_ns"] - 1, "dropped_late": 0, "retained": [], "accepted": 0, "rejected": 0}
