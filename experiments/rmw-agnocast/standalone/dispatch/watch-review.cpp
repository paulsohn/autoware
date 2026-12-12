// Hold an actual watcher in a match callback while changes accumulate.
// Use real leases and event code, without transport or executor timing noise.
#include "graph.hpp"
#include <sys/eventfd.h>
#include <sys/ioctl.h>

#include <chrono>
#include <iostream>
#include <semaphore>

using namespace standalone;
using namespace std::chrono_literals;

namespace {
struct Gate
{
  mutable std::binary_semaphore entered{0}, resume{0};
};

void pause_watcher(const void * data, size_t)
{
  auto gate = static_cast<const Gate *>(data);
  gate->entered.release();
  if (!gate->resume.try_acquire_for(4s)) std::abort();
}

void check(bool ok, const char * reason)
{
  if (!ok) throw std::runtime_error(reason);
}

bool exercise(int count, const char * arm)
{
  Context state;
  rmw_context_t ctx{};
  char enclave[] = "/";
  ctx.options.enclave = enclave;
  ctx.actual_domain_id = 174;
  ctx.implementation_identifier = id;
  ctx.impl = reinterpret_cast<rmw_context_impl_t *>(&state);
  rmw_node_t node{id, nullptr, "review", "/", &ctx};
  Lease owner;
  owner.announce(&node, 'N');
  rmw_qos_profile_t qos{};
  qos.deadline = {0, 100000000};
  auto event = [&](const char * name, rmw_event_type_t kind = RMW_EVENT_SUBSCRIPTION_MATCHED) {
    auto e = std::make_shared<Event>();
    e->context = &state;
    e->name = name;
    e->type = "test";
    e->kind = kind;
    e->publisher = false;
    e->qos = qos;
    return e;
  };
  auto announce = [&](Lease & lease, const char * name) {
    lease.announce(&node, 'P', name, "test", nullptr, &qos);
  };
  auto old = std::make_unique<Lease>();
  announce(*old, "/old");
  Gate gate;
  auto block = event("/block");
  block->data = &gate;
  block->callback = pause_watcher;
  auto late = event("/old");
  auto matched = event("/new");
  auto deadline = event("/new", RMW_EVENT_REQUESTED_DEADLINE_MISSED);
  auto timer = std::make_shared<Deadline>(deadline);
  deadline->requested_timer = timer;
  auto marker = event("/end");
  Lease start, writer, finish;
  std::vector<Lease> padding(count);
  std::unique_ptr<rmw_guard_condition_t, decltype(&rmw_destroy_guard_condition)> guard(
    rmw_create_guard_condition(&ctx), rmw_destroy_guard_condition);
  GraphWatch watch;
  watch.listeners = {block, matched, deadline, marker};
  watch.start(&node, guard.get());
  announce(start, "/block");
  check(gate.entered.try_acquire_for(2s), "watcher did not start");
  for (auto & lease : padding) lease.announce(&node, 'N');
  old.reset();
  announce(writer, "/new");
  timer->sample();
  // This listener has never coexisted with the old writer.
  {
    std::lock_guard lock(watch.mutex);
    watch.listeners.insert(watch.listeners.end() - 1, late);
  }
  eventfd_write(watch.stop, 1);
  announce(finish, "/end");
  int bytes = 0;
  check(ioctl(watch.events, FIONREAD, &bytes) == 0, "queue size");
  check((bytes > 4096) == (count > 128), "unexpected queue depth");
  gate.resume.release();
  std::unique_lock lock(state.mutex);
  check(state.changed.wait_for(lock, 2s, [&] { return marker->total == 1; }), "not drained");
  check(matched->peers.size() == 1 && late->peers.empty(), "final match state");
  bool missed = state.changed.wait_for(lock, 350ms, [&] { return deadline->total > 0; });
  std::cout << "review " << arm << " queued=" << bytes << " phantom=" << late->total
            << " deadline_reported=" << missed << std::endl;
  return !late->total && missed;
}
}

int main(int argc, char ** argv)
{
  if (argc != 2) return 2;
  bool passed = true;
  for (int count : {1, 200, 200, 200}) passed &= exercise(count, argv[1]);
  return passed ? 0 : 1;
}
