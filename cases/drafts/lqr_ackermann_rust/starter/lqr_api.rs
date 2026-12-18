// Typed input matching the public lqr_ackermann schema.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Input {
    /// [lateral_error_m, heading_error_rad]
    pub state: [f64; 2],
    pub speed_mps: f64,
    pub wheelbase_m: f64,
    pub dt_s: f64,
    pub horizon_steps: i32,
    /// Diagonal weights on squared lateral and heading error.
    pub q: [f64; 2],
    /// Final-state diagonal weights.
    pub q_final: [f64; 2],
    pub r: f64,
    pub max_steer_rad: f64,
}
