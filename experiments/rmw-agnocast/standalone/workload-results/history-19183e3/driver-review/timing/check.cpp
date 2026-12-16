#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_subscription.hpp>
#include <rclcpp/rclcpp.hpp>
#include <poll.h>
#include <algorithm>
#include <iostream>
#include <vector>

using Reader = agnocast::IpcSubscription;
using Writer = agnocast::TypeErasedPublisher;
using namespace std::chrono_literals;
using ns = int64_t;
ns now(clockid_t clock = CLOCK_MONOTONIC) {
  timespec ts;
  clock_gettime(clock, &ts);
  return ts.tv_sec * 1000000000LL + ts.tv_nsec;
}
struct Sample { ns start, sequence; };
struct Stats {
  std::vector<ns> times;
  explicit Stats(int n) { times.reserve(n); }
  void report(const char * name) {
    std::sort(times.begin(), times.end());
    std::cout << " " << name << "=" << times.at(times.size()/2)
              << "," << times.at(times.size()*95/100);
  }
};
int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  {
    const std::string mode = argv[1];
    const int readers = std::stoi(argv[2]);
    const bool local = mode == "loop";
    const int warm = local ? 2000 : 200, n = local ? 30000 : 1500;
    rclcpp::Node node(mode);
    auto qos = rclcpp::QoS(64).get_rmw_qos_profile();
    std::string topic = (local ? "/loop" : "/paced") + std::to_string(readers);
    std::unique_ptr<Writer> pub;
    std::vector<std::unique_ptr<Reader>> subs;
    if (mode != "sink") pub = std::make_unique<Writer>("/pub", topic, qos);
    if (mode != "source") {
      for (int j=0; j<readers; ++j)
        subs.emplace_back(std::make_unique<Reader>("/sub", topic, qos, false));
    }
    while (pub && pub->get_subscription_count() != unsigned(readers))
      std::this_thread::sleep_for(1ms);
    Stats publish(n), acquire(n*readers), release(n*readers), delivery(n*readers);
    auto destroy = [](void * p) { ::operator delete(p); };
    std::vector<int> next(readers, -warm);
    ns cpu = 0;
    auto target = std::chrono::steady_clock::now();
    for (int i=-warm; i<n; ++i) {
      if (i==0) cpu = now(CLOCK_PROCESS_CPUTIME_ID);
      if (pub) {
        if (!local) std::this_thread::sleep_until(target += 1ms);
        auto loan = pub->borrow_loaned_message(256);
        auto * data = static_cast<Sample *>(loan.get());
        data->sequence = i;
        const auto start = now();
        data->start = start;
        pub->publish(std::move(loan), destroy);
        const auto end = now();
        if (i>=0) publish.times.push_back(end-start);
      }
      for (int j=0; j<int(subs.size()); ++j) {
        if (next[j]>i) continue;
        auto & sub = *subs[j];
        if (!local) {
          pollfd fd{sub.fd(), POLLIN, 0};
          if (poll(&fd,1,2000)!=1) throw std::runtime_error("timeout");
        }
        const auto entry = now();
        sub.receive([&](Reader::Loan view) {
          const auto ready = now();
          auto * data = static_cast<const Sample *>(view.get());
          const auto age = ready-data->start;
          const auto id = data->sequence;
          if (id!=next[j]++) throw std::runtime_error("sequence");
          const auto before = now();
          view.reset();
          const auto after = now();
          if (id>=0) {
            delivery.times.push_back(age);
            if (local) acquire.times.push_back(ready-entry);
            release.times.push_back(after-before);
          }
        });
        if (next[j]<=i) --j;
      }
    }
    cpu = now(CLOCK_PROCESS_CPUTIME_ID)-cpu;
    if (!subs.empty() && delivery.times.size()!=size_t(n*readers)) throw std::runtime_error("count");
    std::cout << "DATA " << mode << readers << " n=" << n << " cpu=" << cpu/n;
    if (pub) publish.report("publish");
    if (local) acquire.report("acquire");
    if (!subs.empty()) { release.report("release"); delivery.report("delivery"); }
    std::cout << std::endl;
    if (mode=="source") while (pub->get_subscription_count()) std::this_thread::sleep_for(1ms);
  }
  rclcpp::shutdown();
}
