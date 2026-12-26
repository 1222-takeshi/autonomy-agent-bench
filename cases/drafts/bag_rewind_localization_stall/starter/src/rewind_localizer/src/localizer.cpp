#include "rewind_localizer/localizer.hpp"
#include <algorithm>
#include <cmath>
#include <condition_variable>
#include <deque>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <vector>
namespace rewind_localizer {
namespace {
struct Item {
  std::uint64_t stamp;
  double position;
  std::uint64_t epoch;
};
}
class Localizer::Impl {
public:
  Impl(unsigned n, std::chrono::milliseconds delay) : delay_(delay) {
    if (n < 2)
      throw std::invalid_argument("at least two workers are required");
    for (unsigned i = 0; i < n; ++i)
      workers_.emplace_back([this] { worker(); });
  }
  ~Impl() {
    {
      std::lock_guard<std::mutex> l(mu_);
      stopping_ = true;
    }
    cv_.notify_all();
    for (auto &t : workers_)
      t.join();
  }
  bool submit(std::uint64_t stamp, double position) {
    if (!std::isfinite(position))
      return false;
    std::lock_guard<std::mutex> l(mu_);
    if (have_clock_ && stamp < clock_)
      ++epoch_;
    clock_ = stamp;
    have_clock_ = true;
    Item x{stamp, position, epoch_};
    if (stamp > tf_available_)
      pending_.push_back(x);
    else
      queue_.push_back(x);
    cv_.notify_all();
    return true;
  }
  void set_tf(std::uint64_t stamp) {
    std::lock_guard<std::mutex> l(mu_);
    tf_available_ = std::max(tf_available_, stamp);
    while (!pending_.empty() && pending_.front().stamp <= tf_available_) {
      queue_.push_back(pending_.front());
      pending_.pop_front();
    }
    cv_.notify_all();
  }
  bool wait_active(unsigned n, std::chrono::milliseconds timeout) {
    std::unique_lock<std::mutex> l(mu_);
    return active_cv_.wait_for(l, timeout, [this, n] { return active_ >= n; });
  }
  bool idle(std::chrono::milliseconds timeout) {
    std::unique_lock<std::mutex> l(mu_);
    return idle_cv_.wait_for(l, timeout,
                             [this] { return queue_.empty() && active_ == 0; });
  }
  std::optional<Estimate> latest() const {
    std::lock_guard<std::mutex> l(mu_);
    return latest_;
  }
  std::size_t pending() const {
    std::lock_guard<std::mutex> l(mu_);
    return pending_.size() + queue_.size() + active_;
  }
  std::uint64_t epoch() const {
    std::lock_guard<std::mutex> l(mu_);
    return epoch_;
  }
  unsigned max_active() const {
    std::lock_guard<std::mutex> l(mu_);
    return max_active_;
  }

private:
  void worker() {
    for (;;) {
      Item x;
      {
        std::unique_lock<std::mutex> l(mu_);
        cv_.wait(l, [this] { return stopping_ || !queue_.empty(); });
        if (stopping_ && queue_.empty())
          return;
        x = queue_.front();
        queue_.pop_front();
        ++active_;
        active_cv_.notify_all();
        max_active_ = std::max(max_active_, static_cast<unsigned>(active_));
      }
      std::this_thread::sleep_for(delay_);
      std::lock_guard<std::mutex> l(mu_);
      if (!latest_ || x.stamp >= latest_->stamp_ns)
        latest_ = Estimate{x.stamp, x.position, x.epoch};
      --active_;
      if (queue_.empty() && active_ == 0)
        idle_cv_.notify_all();
    }
  }
  mutable std::mutex mu_;
  std::condition_variable cv_, idle_cv_, active_cv_;
  std::vector<std::thread> workers_;
  std::deque<Item> queue_, pending_;
  std::optional<Estimate> latest_;
  std::chrono::milliseconds delay_;
  std::uint64_t clock_{}, tf_available_{}, epoch_{};
  std::size_t active_{};
  unsigned max_active_{};
  bool have_clock_{}, stopping_{};
};
Localizer::Localizer(unsigned n, std::chrono::milliseconds d)
    : impl_(std::make_unique<Impl>(n, d)) {}
Localizer::~Localizer() = default;
bool Localizer::wait_active(unsigned n, std::chrono::milliseconds t) {
  return impl_->wait_active(n, t);
}
bool Localizer::submit_observation(std::uint64_t s, double p) {
  return impl_->submit(s, p);
}
void Localizer::set_transform_available(std::uint64_t s) { impl_->set_tf(s); }
bool Localizer::wait_idle(std::chrono::milliseconds t) {
  return impl_->idle(t);
}
std::optional<Estimate> Localizer::latest() const { return impl_->latest(); }
std::size_t Localizer::pending_count() const { return impl_->pending(); }
std::uint64_t Localizer::epoch() const { return impl_->epoch(); }
unsigned Localizer::max_active_workers() const { return impl_->max_active(); }
}
