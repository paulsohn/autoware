#include <iostream>
#include <vector>
#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_subscription.hpp>
#include <rmw/qos_profiles.h>
#include <poll.h>
#include <filesystem>
#include <fstream>
#include <thread>
using namespace agnocast;
using namespace std::chrono_literals;

template<class F> void until(F ready, const char * why)
{
  auto deadline = std::chrono::steady_clock::now() + 5s;
  while (!ready()) {
    if (std::chrono::steady_clock::now() > deadline) throw std::runtime_error(why);
    std::this_thread::sleep_for(2ms);
  }
}
void mark(const char * name) { std::ofstream(name) << "ready"; }
void wait_mark(const char * name) { until([&]{return std::filesystem::exists(name);}, name); }

int main(int argc, char ** argv)
{
  if (argc != 4) return 1;
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  if (paths.find("/work/candidate/install/agnocastlib/lib/libagnocast.so") == paths.npos) return 2;
  auto qos = rmw_qos_profile_default;
  qos.depth = 1;
  int seq = std::stoi(argv[3]);
  bool kill_reader = std::string(argv[2]) == "reader";
  if (std::string(argv[1]) == "writer") {
    TypeErasedPublisher writer("/sender", "/exit_check", qos);
    until([&]{return writer.get_subscription_count()==1;}, "reader match");
    int freed = 0;
    auto release = [&](void * p) { ++freed; ::operator delete(p); };
    auto msg = writer.borrow_loaned_message(4096);
    new (msg.get()) int(seq);
    writer.publish(std::move(msg), release);
    wait_mark("held");
    if (!kill_reader) {
      mark("kill");
      wait_mark("never");
    }
    if (!writer.remove_and_release(release) || freed) return 3;
    mark("kill");
    wait_mark("dead");
    until([&]{return !writer.remove_and_release(release);}, "return history");
    if (freed != 1) return 4;
  } else {
    IpcSubscription reader("/receiver", "/exit_check", qos, false);
    IpcSubscription::Loan held;
    until([&] {
      pollfd fd{reader.fd(), POLLIN, 0};
      if (poll(&fd, 1, 10) == 1)
        reader.receive([&](IpcSubscription::Loan sample){held = std::move(sample);});
      return bool(held);
    }, "acquire");
    if (*static_cast<const int *>(held.get()) != seq) return 5;
    mark("held");
    if (kill_reader) wait_mark("never");
    wait_mark("dead");
    std::this_thread::sleep_for(100ms);
    auto before = reader.get_publisher_count();
    if (*static_cast<const int *>(held.get()) != seq) return 6;
    held.reset();
    std::cout << "held_count=" << before << " released_count=" << reader.get_publisher_count() << std::endl;
    if (seq == 20) {
      std::vector<TypeErasedPublisher> writers;
      writers.reserve(1024);
      for (int i=0; i<1024; ++i) writers.emplace_back("/replacement", "/exit_check", qos);
      if (reader.get_publisher_count()!=1024) return 7;
      writers.clear();
      if (reader.get_publisher_count()!=0) return 8;
      std::cout << "capacity=1024 remaining=0" << std::endl;
    }
  }
  mark("clean");
}
