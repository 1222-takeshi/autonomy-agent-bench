"""購読順と世代を管理する。"""


class Subscriptions:
    def __init__(self):
        self.generations = {}
        self.active = {}

    def subscribe(self, key):
        if key not in self.active:
            self.generations[key] = 1
            self.active[key] = self.generations[key]

    def unsubscribe(self, key):
        self.active.pop(key, None)

    def snapshot(self):
        return sorted(self.active.items())

    def valid(self, key, generation):
        return self.active.get(key) == generation
