"""有界 FIFO を実装する編集対象。"""
class RingBuffer:
    def __init__(self, capacity, overflow_policy):
        self.items = []

    def enqueue(self, item):
        return None

    def peek(self):
        return None

    def pop(self):
        return None

    def cancel(self):
        return 0

    def snapshot(self):
        return {"last_enqueued_seq": -1, "last_delivered_seq": -1,
                "dropped_count": 0, "queued_seqs": []}
