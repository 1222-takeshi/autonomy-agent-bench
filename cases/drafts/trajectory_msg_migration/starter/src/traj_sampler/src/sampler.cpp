#include "traj_sampler/sampler.hpp"
#include <algorithm>
namespace traj_sampler {
traj_v2_msgs::msg::TimestampedTrajectory
resample(const traj_v2_msgs::msg::TimestampedTrajectory &in, long long step) {
  auto out = in;
  if (step <= 0 || in.points.empty())
    return out;
  out.points.clear();
  for (const auto &p : in.points) {
    auto q = p;
    q.time_from_start_ns = (p.time_from_start_ns / step) * step;
    q.is_stop_point = false;
    out.points.push_back(q);
  }
  std::sort(out.points.begin(), out.points.end(),
            [](const auto &a, const auto &b) {
              return a.time_from_start_ns < b.time_from_start_ns;
            });
  return out;
}
}
