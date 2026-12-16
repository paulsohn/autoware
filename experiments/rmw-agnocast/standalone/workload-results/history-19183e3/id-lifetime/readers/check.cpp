#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_subscription.hpp>
#include <rclcpp/rclcpp.hpp>

#include <fstream>
#include <iostream>
#include <memory>
#include <vector>

using namespace std::chrono_literals;
using agnocast::IpcSubscription;
constexpr size_t MiB = 1u << 20;
void require(bool ok, const char * why) {
  if (!ok) throw std::runtime_error(why);
}
#include "snapshot.hpp"

int main(int argc, char ** argv) {
  rclcpp::init(argc, argv);
  {
    rclcpp::Node node("reader_reuse");
    calibrate();
    const std::string topic = "/reader_reuse";
    auto qos = rclcpp::QoS(1).transient_local().get_rmw_qos_profile();
    agnocast::TypeErasedPublisher pub("/writer", topic, qos);
    int deleted = 0;
    auto destroy = [&](void * p) { ++deleted; ::operator delete(p); };
    auto msg = pub.borrow_loaned_message(256);
    std::memset(msg.get(), 42, 256);
    pub.publish(std::move(msg), destroy);

    auto take = [](IpcSubscription & reader) {
      IpcSubscription::Loan view;
      reader.receive([&](auto loan) { view = std::move(loan); });
      require(view.get() && static_cast<const unsigned char *>(view.get())[255] == 42, "history");
      return view;
    };
    IpcSubscription anchor("/anchor", topic, qos, false);
    auto held = take(anchor);
    using agnocast::ioctl_update_entry_args;
    ioctl_update_entry_args prior{};
    prior.topic_name = {topic.c_str(), topic.size()};
    prior.entry_id = held.get_entry_id();
    for (int i = 0; i < 8192; ++i) {
      IpcSubscription reader("/reader", topic, qos, false);
      auto view = take(reader);
      require(view.get_entry_id() == prior.entry_id, "wrong entry");
      if (i) {
        require(view.get_pubsub_id() > prior.pubsub_id, "reused external ID");
        require(ioctl(agnocast::agnocast_fd, AGNOCAST_RELEASE_SUB_REF_CMD, &prior) == -1 &&
          errno == EINVAL, "stale release accepted");
      }
      prior.pubsub_id = view.get_pubsub_id();
    }
    std::cout << "readers=8192 rejected=8191 last_id=" << prior.pubsub_id << std::endl;
    std::vector<std::unique_ptr<IpcSubscription>> readers;
    auto open = [&] { return std::make_unique<IpcSubscription>("/capacity", topic, qos, false); };
    for (int i = 1; i < MAX_SUBSCRIBER_NUM; ++i) readers.push_back(open());
    bool full = false;
    try { auto excess = open(); }
    catch (const std::system_error & e) { full = e.code().value() == ENOBUFS; }
    require(full, "expected capacity refusal");
    readers.front().reset();
    readers.front() = open();
    auto last = take(*readers.back());
    auto replacement = take(*readers.front());
    require(pub.remove_and_release(destroy) && !deleted, "premature release");
    last.reset();
    replacement.reset();
    require(pub.remove_and_release(destroy) && !deleted, "anchor lost");
    held.reset();
    require(!pub.remove_and_release(destroy) && deleted == 1, "wrong finalization count");
    std::cout << "capacity=" << MAX_SUBSCRIBER_NUM << " replacement=ok deleted=" << deleted << std::endl;
  }
  rclcpp::shutdown();
  std::this_thread::sleep_for(250ms);
  require(!snapshot("shutdown", 0).live, "live after grace");
}
