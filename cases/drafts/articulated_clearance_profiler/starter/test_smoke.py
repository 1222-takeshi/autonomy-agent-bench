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
    import json
    data = json.loads((Path(__file__).parent.parent/'samples'/'practice_seed_7.json').read_text())['scenarios'][0]
    art = importlib.import_module('articulated')
    clear = importlib.import_module('clearance')
    prof = importlib.import_module('profiler')
    trajectory = art.rollout(data)
    assert isinstance(trajectory['segments'], list) and type(trajectory['jackknife']) is bool
    assert isinstance(clear.segment_distance([0, 0], [1, 0], [0, 1], [1, 1]), (int, float))
    assert isinstance(clear.evaluate(data, trajectory)['per_segment'], list)
    assert isinstance(prof.speed_profile(data)['speed_profile_mps'], list)
    result = prof.run(data)
    assert type(result['feasible']) is bool and isinstance(result['violation_reasons'], list)
    assert len(result['speed_profile_mps']) == len(data['path'])+1
    for key in ('min_tractor_clearance_m', 'min_trailer_clearance_m', 'max_articulation_rad', 'total_time_s'):
        assert result[key] is None or isinstance(result[key], (int, float))
    print('interface smoke: OK')


if __name__ == '__main__':
    main()
