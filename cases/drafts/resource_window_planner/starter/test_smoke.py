"""公開smoke: importとinterface形状のみ。"""
from planner import run

result = run({"nodes": 1, "start": 0, "goal": 0, "start_tick": 0, "energy_budget": 0, "edges": []})
assert isinstance(result, dict) and set(result) == {"arrival_tick", "energy", "edge_ids", "departures"}
