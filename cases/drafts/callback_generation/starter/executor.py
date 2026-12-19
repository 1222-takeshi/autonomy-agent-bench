"""再入可能な配送APIの決定的シミュレータ。"""
from collections import deque
from subscriptions import Subscriptions
from checks import obj, array, integer, name


def run(data):
    obj(data, "callbacks active commands")
    callbacks = {}
    for cb in array(data["callbacks"], 0, 20):
        obj(cb, "id topic actions")
        key = name(cb["id"])
        name(cb["topic"])
        if key in callbacks:
            raise ValueError("duplicate callback")
        callbacks[key] = cb
        array(cb["actions"], 0, 10)
    active_ids = array(data["active"], 0, 20)
    if len(set(name(key) for key in active_ids)) != len(active_ids):
        raise ValueError("duplicate active")
    commands = array(data["commands"], 0, 100)

    def validate(op):
        obj(op, "op")
        kind = op["op"]
        if kind in ("subscribe", "unsubscribe"):
            obj(op, "id")
            if name(op["id"]) not in callbacks:
                raise ValueError("unknown callback")
        elif kind == "publish":
            obj(op, "topic value")
            name(op["topic"])
            integer(op["value"], -10**6, 10**6)
        elif kind == "drain":
            obj(op, "limit")
            integer(op["limit"], 0, 1000)
        else:
            raise ValueError("operation")
    for key in active_ids:
        if key not in callbacks:
            raise ValueError("unknown active")
    for cb in callbacks.values():
        for op in cb["actions"]:
            validate(op)
    for op in commands:
        validate(op)
    subscriptions = Subscriptions()
    queue, delivered = deque(), []
    busy = False

    def apply(op):
        nonlocal busy
        kind = op["op"]
        if kind == "subscribe":
            subscriptions.subscribe(op["id"])
        elif kind == "unsubscribe":
            subscriptions.unsubscribe(op["id"])
        elif kind == "publish":
            for key, generation in subscriptions.snapshot():
                if callbacks[key]["topic"] == op["topic"]:
                    queue.append((key, generation, op["value"]))
        else:
            busy = True
            try:
                count = 0
                while queue and count < op["limit"]:
                    key, generation, value = queue.pop()
                    count += 1
                    if not subscriptions.valid(key, generation):
                        continue
                    delivered.append([key, value])
                    for action in callbacks[key]["actions"]:
                        apply(action)
            finally:
                busy = False
    for key in active_ids:
        apply({"op": "subscribe", "id": key})
    for op in commands:
        apply(op)
    pending = sum(subscriptions.valid(key, generation) for key, generation, _ in queue)
    return {"delivered": delivered, "pending": pending}
