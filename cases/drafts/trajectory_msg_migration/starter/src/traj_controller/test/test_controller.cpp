#include "traj_controller/controller.hpp"
#include <gtest/gtest.h>
TEST(TrajectoryController, EmptyInputIsSafe) {
  traj_v2_msgs::msg::TimestampedTrajectory t;
  auto c = traj_controller::compute(t, 0, 0);
  EXPECT_EQ(c.epoch_ns, 0);
  EXPECT_DOUBLE_EQ(c.velocity_mps, 0);
}
