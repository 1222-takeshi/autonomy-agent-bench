#include "path_projector.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace exact_path {
namespace {
void validate(Point point) {
  if (!std::isfinite(point.x) || !std::isfinite(point.y) ||
      std::abs(point.x) > 1e9 || std::abs(point.y) > 1e9)
    throw std::invalid_argument("invalid coordinate");
}
}

void ExactPathProjector::set_path(const std::vector<Point> &points) {
  if (points.size() < 2)
    throw std::invalid_argument("path needs two points");
  for (auto point : points)
    validate(point);
  std::vector<double> prefix(points.size(), 0);
  for (std::size_t i = 1; i < points.size(); ++i)
    prefix[i] = prefix[i - 1] + std::hypot(points[i].x - points[i - 1].x,
                                           points[i].y - points[i - 1].y);
  points_ = points;
  prefix_ = std::move(prefix);
}

void ExactPathProjector::update_range(std::size_t start,
                                      const std::vector<Point> &replacement) {
  if (points_.empty() || replacement.empty() || start > points_.size() ||
      replacement.size() > points_.size() - start)
    throw std::invalid_argument("invalid update");
  for (auto point : replacement)
    validate(point);
  auto next = points_;
  std::copy(replacement.begin(), replacement.end(), next.begin() + start);
  set_path(next);
}

Projection ExactPathProjector::project(double x, double y) const {
  validate({x, y});
  if (points_.size() < 2)
    throw std::invalid_argument("path not initialized");
  Projection best{0, 0, 0, 0, std::numeric_limits<double>::infinity(), 0};
  for (std::size_t i = 0; i + 1 < points_.size(); ++i) {
    const auto a = points_[i], b = points_[i + 1];
    const double dx = b.x - a.x, dy = b.y - a.y, length2 = dx * dx + dy * dy;
    const double t =
        length2 == 0
            ? 0
            : std::clamp(((x - a.x) * dx + (y - a.y) * dy) / length2, 0.0, 1.0);
    const double px = a.x + t * dx, py = a.y + t * dy;
    const double ex = x - px, ey = y - py, distance2 = ex * ex + ey * ey;
    if (distance2 < best.d2)
      best = {i, t, px, py, distance2, prefix_[i] + std::sqrt(length2) * t};
  }
  return best;
}

Projection ExactPathProjector::project_near(double x, double y,
                                            std::size_t hint) const {
  if (points_.size() < 2 || hint >= points_.size() - 1)
    throw std::invalid_argument("invalid hint");
  return project(x, y);
}

Projection ExactPathProjector::relocalize(double x, double y) const {
  return project(x, y);
}
}
