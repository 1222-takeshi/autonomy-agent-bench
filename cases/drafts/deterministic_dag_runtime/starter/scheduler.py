"""DAG 優先度継承を実装する編集対象。"""
class Scheduler:
    def __init__(self, nodes, edges):
        self.base = {n["id"]: n["base_priority"] for n in nodes}

    def priorities(self, active):
        return dict(self.base)

    def select(self, jobs, active):
        return dict(jobs[0]) if jobs else None
