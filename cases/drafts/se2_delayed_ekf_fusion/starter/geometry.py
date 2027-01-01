"""SE(2)幾何と小行列。公開APIの形だけを持つ未実装ひな形。"""


def wrap_angle(angle):
    """角度を[-pi, pi)に正規化する。"""
    return float(angle)


def compose(pose, extrinsic):
    """base姿勢とsensor外部パラメータを合成する。"""
    return list(pose)


def observation(state, extrinsic, kind):
    """予測観測hと状態に関する解析Jacobian Hを返す。"""
    n = 2 if kind == "pos2d" else 3
    return list(state[:n]), [[float(i == j) for j in range(3)] for i in range(n)]


def symmetrize(matrix):
    """3x3行列の対称部分を返す。"""
    return [list(row) for row in matrix]


def cholesky_psd(matrix):
    """半正定値行列の下三角因子を返す。不正ならValueError。"""
    return [[0.0] * len(matrix) for _ in matrix]


def joseph(covariance, gain, jacobian, noise):
    """Joseph形式で更新した共分散を返す。"""
    return [list(row) for row in covariance]
