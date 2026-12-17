#include <agnocast/agnocast_publisher.hpp>
#include <rmw/qos_profiles.h>
#include <dlfcn.h>

#include <fstream>
#include <iostream>
#include <stdexcept>

extern "C" uint32_t agnocast_get_borrowed_publisher_num();

void check(bool ok)
{
  if (!ok) throw std::runtime_error("transport ownership mismatch");
}

int main(int argc, char ** argv)
{
  if (argc != 2) return 2;
  using namespace agnocast;
  auto inject = reinterpret_cast<void (*)(int)>(dlsym(RTLD_DEFAULT, "audit_fail_next"));
  const std::string arm = argv[1];
  check((arm == "clean") == (inject == nullptr));
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  check(paths.find("/work/recovery/" + arm + "/install/agnocastlib/lib/libagnocast.so") != paths.npos);
  TypeErasedPublisher pub("/test", "/check_recovery", rmw_qos_profile_default);
  unsigned freed = 0;
  auto release = [&](void * p) { ++freed; ::operator delete(p); };
  // Request more than the configured pool without touching any payload pages.
  uint64_t gib = 0;
  std::ifstream("/sys/module/agnocast/parameters/mempool_size_gb") >> gib;
  check(gib > 0 && gib < 1024);
  try {
    auto sample = pub.borrow_loaned_message((gib << 30) + 1);
    pub.cancel_message(std::move(sample), release);
    return 3;
  } catch (const std::bad_alloc &) {
    check(!agnocast_get_borrowed_publisher_num());
  }
  if (inject) {
    for (unsigned i = 1; i <= 1000; ++i) {
      auto sample = pub.borrow_loaned_message(4096);
      inject(2);
      try {
        pub.publish(std::move(sample), release);
        return 4;
      } catch (const PublishRejected &) {
        check(!sample && freed == i && !agnocast_get_borrowed_publisher_num());
      }
    }
    auto sample = pub.borrow_loaned_message(4096);
    inject(-1);
    try {
      pub.publish(std::move(sample), release);
      return 5;
    } catch (const std::system_error &) {
      check(!sample && freed == 1000 && !agnocast_get_borrowed_publisher_num());
    }
  }
  auto next = pub.borrow_loaned_message(4096);
  pub.publish(std::move(next), release);
  check(!pub.remove_and_release(release));
  check(freed == (inject ? 1002u : 1u));
  std::cout << "PASS " << arm << " oversize, recovery and finalizers=" << freed << std::endl;
}
