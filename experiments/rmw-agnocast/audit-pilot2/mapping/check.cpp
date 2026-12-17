#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_subscription.hpp>
#include <rmw/qos_profiles.h>

#include <poll.h>
#include <sys/resource.h>
#include <fcntl.h>
#include <iostream>
#include <fstream>
#include <stdexcept>

using namespace agnocast;

void require(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
}

void writer(const std::string & topic)
{
  TypeErasedPublisher pub("/writer", topic, rmw_qos_profile_default);
  auto release = [](void * p) { ::operator delete(p); };
  std::cout << "ready" << std::endl;
  int value;
  while (std::cin >> value) {
    if (!value) break;
    auto sample = pub.borrow_loaned_message(sizeof(int));
    new (sample.get()) int(value);
    pub.publish(std::move(sample), release);
    std::cout << "sent" << std::endl;
  }
  require(!pub.remove_and_release(release), "loan left behind");
}

// Restrict this reader process only. All event descriptors already exist.
bool read_one(IpcSubscription & sub, int expected, int limit)
{
  pollfd ready{sub.fd(), POLLIN, 0};
  require(poll(&ready, 1, 3000) == 1, "no notification");
  rlimit saved{};
  require(!getrlimit(RLIMIT_NOFILE, &saved), "getrlimit");
  if (limit >= 0) {
    rlimit temporary{static_cast<rlim_t>(limit), saved.rlim_max};
    require(!setrlimit(RLIMIT_NOFILE, &temporary), "setrlimit");
  }
  int count = 0;
  bool failed = false;
  try {
    sub.receive([&](IpcSubscription::Loan sample) {
      ++count;
      require(*static_cast<const int *>(sample.get()) == expected, "wrong payload");
    });
  } catch (const std::system_error & e) {
    std::cerr << "receive: " << e.what() << std::endl;
    failed = true;
  }
  require(!setrlimit(RLIMIT_NOFILE, &saved), "restore limit");
  require(count == (failed ? 0 : 1), "wrong admission count");
  return !failed;
}

int main(int argc, char ** argv)
{
  if (argc != 3) return 2;
  if (std::string(argv[1]) == "writer") {
    writer(argv[2]);
    return 0;
  }
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  require(paths.find(argv[1]) != paths.npos, "wrong transport");
  maps.close();
  IpcSubscription a("/reader", "/map_a", rmw_qos_profile_default, false);
  IpcSubscription b("/reader", "/map_b", rmw_qos_profile_default, false);
  IpcSubscription other("/reader2", "/map_b", rmw_qos_profile_default, false);
  // One spare descriptor across both publisher mappings, or none for B.
  int limit = 0;
  while (fcntl(limit, F_GETFD) != -1 || errno != EBADF) ++limit;
  std::cout << "ready" << std::endl;
  int index;
  while (std::cin >> index && index) {
    auto & sub = index == 1 || index == 4 || index == 5 ? a : (index == 3 ? other : b);
    int spare = index == 5 ? 0 : -1;
    if (std::string(argv[2]) == "one" && index <= 2) spare = limit + 1;
    if (std::string(argv[2]) == "zero" && index == 2) spare = 0;
    std::cout << (read_one(sub, index == 3 ? 2 : index, spare) ? "ok" : "error") << std::endl;
  }
}
