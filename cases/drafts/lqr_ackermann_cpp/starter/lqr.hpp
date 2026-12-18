#ifndef LQR_HPP
#define LQR_HPP

#include <array>

namespace lqr {

// Typed input matching the public lqr_ackermann schema.
struct Input {
    // [lateral_error_m, heading_error_rad]
    std::array<double, 2> state;
    double speed_mps;
    double wheelbase_m;
    double dt_s;
    int horizon_steps;
    // Diagonal weights on squared lateral and heading error.
    std::array<double, 2> q;
    // Final-state diagonal weights.
    std::array<double, 2> q_final;
    double r;
    double max_steer_rad;
};

// Return the first steering command in radians.
// Candidate-level validation failures throw std::invalid_argument.
double steer(const Input& input);

}  // namespace lqr

#endif
