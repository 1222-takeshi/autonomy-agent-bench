#include "path_projector.hpp"
#include <cmath>
#include <stdexcept>
int main() {
  exact_path::ExactPathProjector projector;
  projector.set_path({{0, 0}, {4, 0}, {4, 4}});
  auto result = projector.project(2, 1);
  if (result.seg != 0 || result.t != 0.5 || result.px != 2 || result.py != 0 ||
      result.d2 != 1 || result.s != 2)
    throw std::runtime_error("smoke projection mismatch");
  projector.update_range(1, {{2, 0}});
  if (projector.project_near(0, 0, 1).seg != 0)
    throw std::runtime_error("smoke tie mismatch");
  try {
    projector.relocalize(NAN, 0);
  } catch (const std::invalid_argument &) {
    return 0;
  }
  throw std::runtime_error("smoke invalid input accepted");
}
