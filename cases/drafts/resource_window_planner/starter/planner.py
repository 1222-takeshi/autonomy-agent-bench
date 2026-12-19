"""未実装のlane graph planner。"""


def run(data):
    if data["start"] == data["goal"]:
        return {"arrival_tick": data["start_tick"], "energy": 0, "edge_ids": [], "departures": []}
    return None
