#pragma once
#include <traj_v2_msgs/msg/timestamped_trajectory.hpp>
namespace traj_controller {
struct Command {
  double velocity_mps{}, steering_rad{}, stop_distance_m{};
  long long epoch_ns{};
};
Command compute(const traj_v2_msgs::msg::TimestampedTrajectory &, double x,
                double y);
}
