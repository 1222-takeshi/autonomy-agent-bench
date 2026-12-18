from solution import plan


if __name__ == "__main__":
    data = {"bounds": [0, 0, 10, 10], "obstacles": [], "start": [0, 0], "goal": [8, 8],
            "step_m": 1, "iterations": 0, "goal_bias": 0.2, "seed": 7}
    assert plan(data) == [[0, 0], [8, 8]]
