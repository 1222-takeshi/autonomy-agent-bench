"""検証・順序付けから状態機械へ接続する。"""
from events import ordered_events
from state import replay


def run(data):
    return replay(*ordered_events(data))
