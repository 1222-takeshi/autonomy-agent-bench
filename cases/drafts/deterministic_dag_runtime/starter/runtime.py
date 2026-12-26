"""単一 CPU の離散イベント実行を実装する編集対象。"""
from ringbuf import RingBuffer
from scheduler import Scheduler


def run(data):
    Scheduler([], [])
    RingBuffer(1, "drop_oldest")
    return {"trace": [], "counts": {"executed_on_time": 0, "executed_late": 0,
            "dropped_overflow": 0, "canceled_stale": 0}, "finish_ns": 0,
            "pending_count": 0, "subscriptions": {}}
