"""経路世代と停止確認を持つ解除gate。"""
from checks import obj, array, integer

PRIORITY = {"route": 0, "hazard": 1, "clear": 2, "stopped": 3, "request": 4, "tick": 5}


def ordered_events(data):
    obj(data, "hold_ns timeout_ns events")
    hold = integer(data["hold_ns"], 0, 10**12)
    timeout = integer(data["timeout_ns"], 1, 10**12)
    events = array(data["events"])
    for event in events:
        obj(event, "t_ns epoch kind")
        integer(event["t_ns"])
        integer(event["epoch"], 0, 10**9)
        if not isinstance(event["kind"], str) or event["kind"] not in PRIORITY:
            raise ValueError("kind")
    ordered = sorted(enumerate(events), key=lambda pair:
                     (pair[1]["t_ns"], -PRIORITY[pair[1]["kind"]], pair[0]))
    return hold, timeout, ordered
