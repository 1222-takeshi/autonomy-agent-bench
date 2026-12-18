#include "traj_adapter/adapter.hpp"
#include <cmath>
namespace traj_adapter {
bool convert(const LegacyTrajectory &in, const std::string &expected,
             traj_v2_msgs::msg::TimestampedTrajectory *out) {
  if (!out || in.frame_id.empty() || in.frame_id != expected ||
      in.points.empty())
    return false;
  out->header.frame_id = in.frame_id;
  out->header.stamp.sec = static_cast<int32_t>(in.epoch_ns / 1000000000LL);
  out->header.stamp.nanosec = static_cast<uint32_t>(in.epoch_ns % 1000000000LL);
  out->epoch_ns = (in.epoch_ns / 1000000LL) * 1000000LL;
  out->points.clear();
  for (const auto &p : in.points) {
    traj_v2_msgs::msg::TimestampedTrajectoryPoint q;
    q.x = p.x;
    q.y = p.y;
    q.yaw = p.yaw;
    q.longitudinal_velocity_mps = std::abs(p.velocity_mps);
    q.time_from_start_ns = p.time_from_start_ns;
    q.is_stop_point = false;
    out->points.push_back(q);
  }
  return true;
}
}
