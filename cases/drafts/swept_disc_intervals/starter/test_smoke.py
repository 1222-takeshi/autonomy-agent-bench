"""公開smoke: importとinterface形状のみ。"""
from collision import run

result = run({"a": [[0, 0, 0]], "b": [[0, 0, 0]], "radius_a_m": 1, "radius_b_m": 1})
assert set(result) == {"origin_ns", "intervals_s"} and isinstance(result["intervals_s"], list)
