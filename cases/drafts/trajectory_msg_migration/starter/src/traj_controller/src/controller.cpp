#include "traj_controller/controller.hpp"
#include <cmath>
namespace traj_controller {
Command compute(const traj_v2_msgs::msg::TimestampedTrajectory &t, double x,
                double y) {
  Command c;
  c.epoch_ns = t.epoch_ns;
  if (t.points.empty())
    return c;
  const auto &p = t.points.front();
  c.velocity_mps = std::abs(p.longitudinal_velocity_mps);
  c.steering_rad = std::atan2(p.y - y, p.x - x);
  c.stop_distance_m = p.is_stop_point ? std::hypot(p.x - x, p.y - y) : 0.0;
  return c;
}
}
