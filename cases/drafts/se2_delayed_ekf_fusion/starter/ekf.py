"""定twist SE(2) EKF。形のみのひな形。"""
from geometry import observation


def predict(state, covariance, control, dt, process_noise):
    """予測状態、共分散、解析Fを返す。"""
    return list(state), [list(r) for r in covariance], [[float(i == j) for j in range(3)] for i in range(3)]


def update(state, covariance, event):
    """観測更新後の状態、共分散、採用bool、距離二乗を返す。"""
    observation(state, event["extrinsic"], event["kind"])
    return list(state), [list(r) for r in covariance], False, 0.0
