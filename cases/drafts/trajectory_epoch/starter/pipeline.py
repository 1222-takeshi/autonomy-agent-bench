"""codec・補間・制御をつなぐ公開エントリ。"""
from checks import obj, integer, vector, real
from codec import decode
from sampling import sample
from control import command


def run(data):
    obj(data, "packet query_ns ego wheelbase_m max_steer_rad")
    query = integer(data["query_ns"])
    ego = vector(data["ego"], 3)
    wheelbase = real(data["wheelbase_m"], 0.1, 10)
    limit = real(data["max_steer_rad"], 0.001, 1.5)
    points = decode(data["packet"])
    target = sample(points, query)
    return {"target": target, "command": command(target, ego, wheelbase, limit)}
