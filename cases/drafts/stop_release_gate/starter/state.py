"""世代ごとの状態遷移。"""


def replay(hold, timeout, ordered):
    epoch, start, state = 0, 0, "BLOCKED"
    clear, stopped, requested = None, None, False
    result = []
    for _, event in ordered:
        t, kind, token = event["t_ns"], event["kind"], event["epoch"]
        accepted = token <= epoch and kind != "route"
        if kind == "route" and token > epoch:
            epoch, start, state = token, t, "BLOCKED"
            clear, stopped, requested = None, None, False
            accepted = True
        if accepted and state not in ("FAULT", "DRIVE"):
            if kind == "hazard":
                clear, stopped, requested = None, None, False
            elif kind == "clear":
                clear = t
            elif kind == "stopped" and stopped is None:
                stopped = t
            elif kind == "request":
                requested = state == "READY"
            if t - start > timeout:
                state = "FAULT"
            elif clear is None or stopped is None:
                state = "BLOCKED"
            elif t - min(clear, stopped) < hold:
                state = "HOLD"
            else:
                state = "DRIVE" if requested else "READY"
        elif accepted and state == "DRIVE" and kind == "hazard":
            state, start = "BLOCKED", t
            clear, stopped, requested = None, None, False
        result.append({"t_ns": t, "epoch": epoch, "state": state})
    return result
