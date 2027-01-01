"""旧v1形式のdecoder。v2対応が必要。"""


def decode(packet):
    return [[int(float(packet["base_ns"]) + p["dt_ns"]), p["x_m"],
             p["y_m"], p["yaw_rad"], p["v_mps"]] for p in packet["points"]]
