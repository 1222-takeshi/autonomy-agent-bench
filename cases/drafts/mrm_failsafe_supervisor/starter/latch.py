"""MRM latchと一度限り解除の形のみのひな形。"""


def advance(config, memory, channels, active, level, now_ns, speed, token=None):
    """(新memory, clear_accepted)を返す。"""
    return dict(memory), False


def speed_cap(config, memory, active):
    """状態とactive channelから速度上限を返す。"""
    return float(config["nominal_cap"])
