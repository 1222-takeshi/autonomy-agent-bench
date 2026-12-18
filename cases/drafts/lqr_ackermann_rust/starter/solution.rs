use crate::lqr_api::Input;

/// Return the first steering command in radians.
/// Candidate-level validation failures return Err without panicking.
pub fn steer(input: &Input) -> Result<f64, String> {
    // Placeholder: always returns zero and does not solve or validate the task.
    let _ = input;
    Ok(0.0)
}
