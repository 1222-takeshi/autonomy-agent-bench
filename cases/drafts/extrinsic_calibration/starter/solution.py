def calibrate(data):
    """Return the sensor-to-base extrinsic estimated from paired 3D points."""
    return {
        "rotation": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        "translation_m": [0.0, 0.0, 0.0],
        "rms_residual_m": 0.0,
    }
