mod lqr_api;
mod solution;

use lqr_api::Input;

fn main() {
    // One step with zero final weights has the documented trivial command 0.
    let data = Input {
        state: [1.0, 0.2],
        speed_mps: 1.0,
        wheelbase_m: 2.0,
        dt_s: 0.1,
        horizon_steps: 1,
        q: [1.0, 1.0],
        q_final: [0.0, 0.0],
        r: 1.0,
        max_steer_rad: 0.5,
    };
    match solution::steer(&data) {
        Ok(value) => {
            assert!(value.is_finite() && value.abs() < 1e-9, "smoke test failed");
        }
        Err(message) => panic!("smoke test failed: valid input rejected: {}", message),
    }
}
