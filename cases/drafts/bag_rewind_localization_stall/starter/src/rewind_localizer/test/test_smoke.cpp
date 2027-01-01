#include "rewind_localizer/localizer.hpp"
#include <gtest/gtest.h>
TEST(RewindLocalizer, PublishesAnObservation) {
  rewind_localizer::Localizer node(2, std::chrono::milliseconds(0));
  node.set_transform_available(10);
  ASSERT_TRUE(node.submit_observation(10, 2.5));
  ASSERT_TRUE(node.wait_idle(std::chrono::milliseconds(200)));
  ASSERT_TRUE(node.latest().has_value());
  EXPECT_DOUBLE_EQ(node.latest()->position_m, 2.5);
}
