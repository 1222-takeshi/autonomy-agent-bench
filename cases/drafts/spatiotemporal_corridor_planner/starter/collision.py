"""連続衝突・優先通行判定の未実装ひな形。"""


def swept_disc(p0, p1, q0, q1, radius, dt, eps=1e-12):
    """線形移動する2点の距離がradius以下になるかを返す。"""
    return False


def blocked(config, p0, p1, t0, t1):
    """区間全体の衝突またはpriority zone違反ならTrue。"""
    return False
