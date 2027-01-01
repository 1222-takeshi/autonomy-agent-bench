"""公開smoke: 戻り値の形のみ。正しさ・最適性は検証しない。"""
from collision import swept_disc, blocked
from kinematics import transition
from planner import run


def main():
    d = {"lanes": 2, "lane_width": 3.0, "dt": 1.0, "horizon": 1,
         "speed_grid": [0.0, 1.0], "s_resolution": 0.5, "s_max": 20, "goal_s": 5.0,
         "a_min": -2.0, "a_max": 2.0, "v_min_lc": 0.5, "cooldown_steps": 1,
         "a_lat_max": 10.0, "target_lane": 0, "ego_radius": 0.2, "margin": 0.0,
         "start": {"s_idx": 0, "lane": 0, "v_idx": 1, "lc_cooldown": 0},
         "obstacles": [], "zones": []}
    assert type(swept_disc([0.,0.], [1.,0.], [5.,0.], [5.,0.], 0.2, 1.0)) is bool
    assert type(blocked(d, [0.,0.], [1.,0.], 0., 1.)) is bool
    assert transition(d, d["start"], 0, 1) is None or isinstance(transition(d, d["start"], 0, 1), dict)
    out = run(d)
    assert type(out["feasible"]) is bool and isinstance(out["trajectory"], list)
    assert out["metrics"] is None or isinstance(out["metrics"], dict)


if __name__ == "__main__":
    main()
