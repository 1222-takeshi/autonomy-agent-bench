"""公開 smoke はインターフェースと型のみを確認する。正しさは採点しない。"""
import argparse
import importlib
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--starter-dir', type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).parent))
    sys.path.insert(0, str(args.starter_dir))
    ring = importlib.import_module('ringbuf').RingBuffer(2, 'drop_oldest')
    assert isinstance(ring.snapshot(), dict)
    assert callable(ring.enqueue) and callable(ring.peek) and callable(ring.pop) and callable(ring.cancel)
    sched = importlib.import_module('scheduler').Scheduler([{'id': 'n', 'base_priority': 1}], [])
    assert isinstance(sched.priorities([]), dict)
    assert sched.select([], []) is None
    result = importlib.import_module('runtime').run(
        {'topics': [], 'nodes': [], 'edges': [], 'publishers': [], 'timers': []})
    assert isinstance(result, dict) and isinstance(result['trace'], list)
    assert isinstance(result['counts'], dict) and isinstance(result['subscriptions'], dict)
    assert type(result['finish_ns']) is int and type(result['pending_count']) is int
    print('interface smoke: OK')


if __name__ == '__main__':
    main()
