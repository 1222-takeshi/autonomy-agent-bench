def plan(data):
    """Return a path from start to goal."""
    if data["start"] == data["goal"]:
        return [data["start"]]
    return [data["start"], data["goal"]]
