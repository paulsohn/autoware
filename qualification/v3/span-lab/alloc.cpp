#include "stats.hpp"
#include <agnocast/ipc_publisher.hpp>
#include <nav_msgs/msg/path.hpp>
#include <rmw/qos_profiles.h>
#include <cstring>
#include <string>

bool observe_init;
using Bytes = std::vector<uint8_t>;
using Path = nav_msgs::msg::Path;
void prepare(Bytes &v, int n) {
  v.resize(4194304);
  // Force resize initialization to be observable before the payload fill.
  if (observe_init)
    asm volatile("" : : "g"(v.data()) : "memory");
  std::memset(v.data(), n, v.size());
}
void prepare(Path &path, int n) {
  path.poses.resize(512);
  for (auto &p : path.poses) {
    p.header.frame_id.assign(80, char(n));
    p.pose.position.x = n;
  }
}
void check(const Bytes &v, int n, bool shm) {
  require(v.size() == 4194304 && v.front() == n && v.back() == n, "frame");
  require(agnocast::is_in_local_mempool(v.data(), v.size()) == shm, "byte provenance");
}
void check(const Path &path, int n, bool shm) {
  auto &v = path.poses;
  require(v.size() == 512 &&
              agnocast::is_in_local_mempool(v.data(), v.size() * sizeof(v[0])) == shm,
          "poses");
  for (const auto &p : v) {
    auto &id = p.header.frame_id;
    require(id.size() == 80 && id.back() == char(n) && p.pose.position.x == n, "label");
    require(agnocast::is_in_local_mempool(id.data(), id.size()) == shm, "string provenance");
  }
}
template <class T> void bench(const std::string &mode) {
  bool loan = mode == "loan", reuse = mode == "reuse", shared = mode == "shared" || loan;
  require((shared || mode == "hook") == (agnocast::agnocast_fd >= 0), "preload selection");
  std::unique_ptr<agnocast::IpcPublisher> pub;
  if (loan)
    pub = std::make_unique<agnocast::IpcPublisher>("/allocator", "/alloc", rmw_qos_profile_default);
  std::vector<int64_t> prepared, released;
  T fixed;
  if (reuse)
    prepare(fixed, 0);
  Usage start;
  for (int i = 0; i < 110; i++) {
    int64_t a = now_ns(), b;
    if (loan) {
      auto msg = pub->borrow_loaned_message(sizeof(T));
      auto *ptr = new (msg.get()) T;
      prepare(*ptr, i);
      b = now_ns();
      if (i < 10)
        check(*ptr, i, true);
      pub->cancel_message(std::move(msg), [](void *p) { delete static_cast<T *>(p); });
    } else if (reuse) {
      prepare(fixed, i);
      b = now_ns();
      if (i < 10)
        check(fixed, i, false);
    } else {
      agnocast::PublisherAllocationScope scope(shared);
      T tmp;
      prepare(tmp, i);
      b = now_ns();
      if (i < 10)
        check(tmp, i, shared);
      // Keep the stores observable even in the timed loop.
      asm volatile("" : : "g"(&tmp) : "memory");
    }
    asm volatile("" : : : "memory");
    auto c = now_ns();
    if (i == 9)
      start = Usage();
    if (i >= 10) {
      prepared.push_back(b - a);
      released.push_back(c - a);
    }
  }
  Usage end;
  report(prepared);
  report(released);
  resources(start, end);
  std::cout << '\n';
}
int main(int argc, char **argv) {
  require(argc == 3, "args");
  observe_init = std::getenv("OBSERVE_INIT") != nullptr;
  if (std::string(argv[2]) == "path")
    bench<Path>(argv[1]);
  else
    bench<Bytes>(argv[1]);
}
