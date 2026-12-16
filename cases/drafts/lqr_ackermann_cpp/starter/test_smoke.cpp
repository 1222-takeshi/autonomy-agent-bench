#include <cmath>
#include <iostream>

#include "lqr.hpp"

int main() {
    // One step with zero final weights has the documented trivial command 0.
    const lqr::Input data{{1.0, 0.2}, 1.0, 2.0, 0.1, 1,
                          {1.0, 1.0}, {0.0, 0.0}, 1.0, 0.5};
    const double value = lqr::steer(data);
    if (!std::isfinite(value) || std::fabs(value) >= 1e-9) {
        std::cerr << "smoke test failed\n";
        return 1;
    }
    return 0;
}
