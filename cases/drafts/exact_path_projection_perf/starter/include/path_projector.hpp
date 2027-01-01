#pragma once
#include <cstddef>
#include <vector>

namespace exact_path {
struct Point {
  double x;
  double y;
};
struct Projection {
  std::size_t seg;
  double t, px, py, d2, s;
};

class ExactPathProjector {
public:
  void set_path(const std::vector<Point> &points);
  void update_range(std::size_t start_idx,
                    const std::vector<Point> &new_points);
  Projection project(double x, double y) const;
  Projection project_near(double x, double y, std::size_t hint_seg) const;
  Projection relocalize(double x, double y) const;

private:
  std::vector<Point> points_;
  std::vector<double> prefix_;
};
}
