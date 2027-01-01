#pragma once
#include <traj_v2_msgs/msg/timestamped_trajectory.hpp>
namespace traj_sampler {
traj_v2_msgs::msg::TimestampedTrajectory
resample(const traj_v2_msgs::msg::TimestampedTrajectory &, long long step_ns);
}
