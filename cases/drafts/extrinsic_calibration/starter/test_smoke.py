"""Public smoke test: interface shape and the identity case only."""
from solution import calibrate


if __name__ == "__main__":
    points = [[1.0, 0.0, 0.0], [0.0, 2.0, 0.0], [0.0, 0.0, 3.0]]
    result = calibrate({"sensor_points_m": points, "base_points_m": points})
    assert set(result) == {"rotation", "translation_m", "rms_residual_m"}
    assert [len(row) for row in result["rotation"]] == [3, 3, 3]
    for i in range(3):
        for j in range(3):
            assert abs(result["rotation"][i][j] - (i == j)) < 1e-9
    assert all(abs(value) < 1e-9 for value in result["translation_m"])
    assert abs(result["rms_residual_m"]) < 1e-9
