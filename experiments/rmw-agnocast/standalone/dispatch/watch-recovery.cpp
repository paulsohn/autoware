// Simulate a single interrupted lease read. Check the next listener's
// answer against a fresh scan without changing the publisher again.
#include "graph.cpp"

#include <iostream>

namespace {
bool interrupt_next = false;
}
extern "C" ssize_t __real_pread(int, void *, size_t, off_t);
extern "C" ssize_t __wrap_pread(int fd, void * data, size_t count, off_t offset)
{
  if (interrupt_next) {
    interrupt_next = false;
    errno = EINTR;
    return -1;
  }
  return __real_pread(fd, data, count, offset);
}

int main()
{
  rmw_context_t ctx{};
  char enclave[] = "/";
  ctx.options.enclave = enclave;
  ctx.actual_domain_id = 175;
  rmw_node_t node{standalone::id, nullptr, "recovery", "/", &ctx};
  Lease owner;
  owner.announce(&node, 'N');
  WatchedPeers index;
  if (!index.update(&node, nullptr, 0).empty()) return 2;
  Lease writer;
  writer.announce(&node, 'P', "/live", "test");
  alignas(inotify_event) char buffer[sizeof(inotify_event) + 256]{};
  auto event = new (buffer) inotify_event{};
  event->len = 256;
  event->mask = IN_MOVED_TO;
  fs::path(writer.path).filename().string().copy(event->name, event->len - 1);
  interrupt_next = true;
  auto first = index.update(&node, buffer, sizeof(buffer));
  if (interrupt_next) return 2;
  auto listener = index.update(&node, nullptr, 0);
  Lease unrelated;
  unrelated.announce(&node, 'N');
  std::memset(event->name, 0, event->len);
  fs::path(unrelated.path).filename().string().copy(event->name, event->len - 1);
  auto later = index.update(&node, buffer, sizeof(buffer));
  auto records = snapshot(&node);
  size_t live = 0;
  for (auto & record : records) live += record.meta.kind == 'P';
  std::cout << "interrupted=" << first.size() << " listener=" << listener.size()
            << " unrelated=" << later.size() << " full_scan=" << live << std::endl;
  if (live != 1) return 2;
  return listener.size() == live && later.size() == live ? 0 : 1;
}
