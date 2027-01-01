#pragma once
#include <string>
#include <traj_v2_msgs/msg/timestamped_trajectory.hpp>
#include <vector>
namespace traj_adapter {
struct LegacyPoint {
  double x{}, y{}, yaw{}, velocity_mps{};
  long long stamp_ns{}, time_from_start_ns{};
  bool stop{};
};
struct LegacyTrajectory {
  std::string frame_id;
  long long epoch_ns{};
  std::vector<LegacyPoint> points;
};
bool convert(const LegacyTrajectory &, const std::string &expected_frame,
             traj_v2_msgs::msg::TimestampedTrajectory *out);
}
