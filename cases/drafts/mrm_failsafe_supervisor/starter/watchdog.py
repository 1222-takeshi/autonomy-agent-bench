"""複数channel監視の形のみのひな形。"""


def evaluate(config, channels, now_ns, last_t_ns):
    """(更新channel辞書, active名list, level)を返す。"""
    return dict(channels), [], "nominal"
