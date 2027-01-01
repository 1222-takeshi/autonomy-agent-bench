"""公開smoke: importと戻り値の形だけを検証する。"""
from geometry import observation, cholesky_psd
from ekf import predict, update
from replay import run


def main():
    p = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    e = {"kind": "pos2d", "t_ns": 0, "sensor_id": "gps", "seq": 0,
         "z": [0.0, 0.0], "R": [[1.0, 0.0], [0.0, 1.0]], "extrinsic": [0.0, 0.0, 0.0], "gate": 9.0}
    assert len(observation([0.0]*3, [0.0]*3, "pos2d")) == 2
    assert len(cholesky_psd(p)) == 3
    assert len(predict([0.0]*3, p, [0.0, 0.0], 0.0, p)) == 3
    assert len(update([0.0]*3, p, e)) == 4
    out = run({"initial": {"t_ns": 0, "state": [0.0]*3, "covariance": p, "control": [0.0, 0.0]},
               "lag_ns": 100, "process_noise": p, "events": [e]})
    assert isinstance(out, dict) and len(out["state"]) == 3 and len(out["covariance"]) == 3
    assert isinstance(out["checkpoint"], dict) and isinstance(out["retained"], list)


if __name__ == "__main__":
    main()
