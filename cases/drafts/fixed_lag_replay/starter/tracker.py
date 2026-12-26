"""固定lag再生器の実装用ひな形。仕様はREADMEを参照。"""


def run(data):
    return [{"t_ns": m["t_ns"], "x_m": m["x_m"], "v_mps": 0.0,
             "retained_ns": []} for m in data["measurements"]]
