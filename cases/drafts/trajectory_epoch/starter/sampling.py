"""旧nearest-point実装。"""


def sample(points, query_ns):
    return min(points, key=lambda p: abs(p[0] - query_ns))[1:]
