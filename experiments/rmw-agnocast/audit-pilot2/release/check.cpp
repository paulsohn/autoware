#include <agnocast/agnocast_publisher.hpp>
#include <agnocast/agnocast_subscription.hpp>
#include <rmw/qos_profiles.h>

#include <dlfcn.h>
#include <poll.h>
#include <fstream>
#include <iostream>
#include <thread>
#include <future>

using namespace agnocast;
using Loan = IpcSubscription::Loan;
void check(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
}

Loan receive(IpcSubscription & sub, int value)
{
  pollfd fd{sub.fd(), POLLIN, 0};
  check(poll(&fd, 1, 2000) == 1, "missing notification");
  Loan held;
  sub.receive([&](Loan msg) {
    check(!held && *static_cast<const int *>(msg.get()) == value, "bad payload");
    held = std::move(msg);
  });
  check(bool(held), "missing sample");
  return held;
}

int main(int argc, char ** argv)
{
  if (argc != 4) return 2;
  const std::string arm = argv[1], mode = argv[2];
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  check(paths.find(argv[3]) != paths.npos, "wrong transport");
  auto inject = reinterpret_cast<void (*)(int)>(dlsym(RTLD_DEFAULT, "audit_release_error"));
  check((arm == "installed" || arm == "clean") == !inject, "wrong fixture");
  auto qos = rmw_qos_profile_default;
  qos.depth = 1;
  auto reader = std::make_unique<IpcSubscription>("/reader", "/release", qos, false);
  IpcSubscription sibling("/peer", "/release", qos, false);
  unsigned freed = 0;
  auto release = [&](void * p) { ++freed; ::operator delete(p); };
  unsigned sent = 0;
  auto publish = [&](TypeErasedPublisher & writer) {
    auto msg = writer.borrow_loaned_message(4096);
    new (msg.get()) int(++sent);
    writer.publish(std::move(msg), release);
  };
  if (mode == "race") {
    for (int i = 0; i < 250; ++i) {
      TypeErasedPublisher writer("/writer", "/release", qos);
      publish(writer);
      auto first = receive(*reader, sent);
      auto last = first;
      first.reset();
      auto peer = receive(sibling, sent);
      check(writer.remove_and_release(release) && freed + 1 == sent, "released too early");
      std::promise<void> gate;
      auto ready = gate.get_future().share();
      std::thread worker([&, loan = std::move(last)]() mutable {
        ready.wait();
        check(*static_cast<const int *>(loan.get()) == int(sent), "retired sample");
        loan.reset();
      });
      gate.set_value();
      peer.reset();
      writer.remove_and_release(release);
      worker.join();
      check(!writer.remove_and_release(release) && freed == sent, "history not drained");
    }
    std::cout << "PASS " << arm << " race sent=" << sent << " released=" << freed << std::endl;
    return 0;
  }
  TypeErasedPublisher writer("/writer", "/release", qos);
  bool stopped = false;
  for (unsigned i = 0; i < 64; ++i) {
    publish(writer);
    receive(sibling, sent).reset();
    if (stopped) continue;
    Loan sample;
    try {
      sample = receive(*reader, sent);
    } catch (const std::system_error & e) {
      check(std::string(e.what()).find("release") != std::string::npos, e.what());
      stopped = true;
      continue;
    }
    if (mode == "once" && i == 0) inject(1);
    if (mode == "persistent") inject(2);
    if (mode == "invalid") inject(-1);
    sample.reset();
    inject(0);
  }
  const bool pending = writer.remove_and_release(release);
  auto pinned = sent - freed;
  std::cout << arm << " " << mode << " pinned=" << pinned << " stopped=" << stopped << std::endl;
  const bool should_stop = arm == "stop" && mode != "once";
  const unsigned expected = mode == "once" ? unsigned(arm == "log") : (should_stop ? 1u : 64u);
  check(pinned == expected && stopped == should_stop, "unexpected release outcome");
  check(pending == (pinned != 0), "pending mismatch");
  reader.reset();
  check(!writer.remove_and_release(release) && freed == sent, "subscriber removal did not drain");
  auto replacement = std::make_unique<IpcSubscription>("/replacement", "/release", qos, false);
  TypeErasedPublisher fresh("/writer", "/release", qos);
  publish(fresh);
  receive(*replacement, sent).reset();
  receive(sibling, sent).reset();
  check(!fresh.remove_and_release(release) && freed == sent, "replacement held history");
  std::cout << "PASS " << arm << " " << mode << " released=" << freed << std::endl;
}
