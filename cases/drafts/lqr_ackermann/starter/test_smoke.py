from solution import steer


if __name__ == "__main__":
    data = {"state": [1, 0.2], "speed_mps": 1, "wheelbase_m": 2, "dt_s": 0.1,
            "horizon_steps": 1, "q": [1, 1], "q_final": [0, 0], "r": 1,
            "max_steer_rad": 0.5}
    assert abs(steer(data)) < 1e-9
