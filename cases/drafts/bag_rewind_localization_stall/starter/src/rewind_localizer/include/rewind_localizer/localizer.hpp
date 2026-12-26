#pragma once
#include <chrono>
#include <cstdint>
#include <memory>
#include <optional>
namespace rewind_localizer {
struct Estimate {
  std::uint64_t stamp_ns{};
  double position_m{};
  std::uint64_t epoch{};
};
class Localizer {
public:
  explicit Localizer(unsigned worker_threads = 2,
                     std::chrono::milliseconds processing_delay =
                         std::chrono::milliseconds(2));
  ~Localizer();
  Localizer(const Localizer &) = delete;
  Localizer &operator=(const Localizer &) = delete;
  bool submit_observation(std::uint64_t stamp_ns, double position_m);
  void set_transform_available(std::uint64_t stamp_ns);
  bool wait_idle(std::chrono::milliseconds timeout);
  std::optional<Estimate> latest() const;
  std::size_t pending_count() const;
  std::uint64_t epoch() const;
  unsigned max_active_workers() const;
  bool wait_active(unsigned count, std::chrono::milliseconds timeout);

private:
  class Impl;
  std::unique_ptr<Impl> impl_;
};
}
