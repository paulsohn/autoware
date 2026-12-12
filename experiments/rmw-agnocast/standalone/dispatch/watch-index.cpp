// Include the private translation unit to drive its internal index directly.
#include "graph.cpp"

#include <iostream>

int main()
{
  rmw_context_t context{};
  char enclave[] = "/";
  context.options.enclave = enclave;
  context.actual_domain_id = 174;
  rmw_node_t node{standalone::id, nullptr, "watch_test", "/", &context};
  standalone::Lease owner;
  owner.announce(&node, 'N');
  WatchedPeers index;
  auto check = [&](const char * buffer, size_t size, std::string expected) {
    auto peers = index.update(&node, buffer, size);
    if (peers.size() != size_t(!expected.empty()) ||
        (!expected.empty() && peers.front().name != expected))
      throw std::runtime_error("stale graph peer");
  };
  check(nullptr, 0, "");
  standalone::Lease original;
  original.announce(&node, 'P', "/old", "test");
  // Simulate a lost creation notification followed by queue overflow.
  inotify_event overflow{};
  overflow.mask = IN_Q_OVERFLOW;
  check(reinterpret_cast<const char *>(&overflow), sizeof(overflow), "/old");

  // A stale delete must not remove the new holder of the same name.
  standalone::Lease replacement;
  replacement.announce(&node, 'S', "/new", "test");
  fs::rename(replacement.path, original.path);
  replacement.path = original.path;
  close(original.fd);
  original.fd = -1;
  auto name = fs::path(replacement.path).filename().string();
  alignas(inotify_event) char buffer[sizeof(inotify_event) + 256]{};
  auto event = new (buffer) inotify_event{};
  event->len = 256;
  event->mask = IN_DELETE;
  name.copy(event->name, event->len - 1);
  check(buffer, sizeof(buffer), "/new");

  // A writer killed before unlink leaves an unlocked file.
  close(replacement.fd);
  replacement.fd = -1;
  event->mask = IN_CLOSE_WRITE;
  check(buffer, sizeof(buffer), "");
  if (fs::exists(replacement.path)) throw std::runtime_error("stale lease");
  std::cout << "overflow rebuild, name reuse and stale lease passed\n";
}
