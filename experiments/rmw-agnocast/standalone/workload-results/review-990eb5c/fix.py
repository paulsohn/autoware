from pathlib import Path
src=Path(__file__).parent/'rmw_agnocast/src'
p=src/'context.cpp'
s=p.read_text().replace('#include <optional>\n','').replace('#include <new>', '#include <new>\n#include <optional>')
s=s.replace('race_fd','worker_fd')
s=s.replace('  ~LocalWaitSet() { if (worker_fd >= 0) close(worker_fd); }','''  ~LocalWaitSet()
  {
    if (worker_fd >= 0) close(worker_fd);
  }''')
start=s.index('    if (subs)\n      for',s.index('std::vector<std::pair<size_t, void *>> starts;'))
end=s.index('      if (fd < 0)',start)
s=s[:start]+'''    auto & local = *static_cast<LocalWaitSet *>(set);
    bool competing = false;
    if (subs) {
      for (size_t i = 0; i < subs->subscriber_count; ++i) {
        auto sub = subs->subscribers[i];
        if (!sub) continue;
        const bool direct = is_direct_reader(sub);
        if (!direct && (subs->subscriber_count != 1 ||
                        (timeout && !timeout->sec && !timeout->nsec) || active()))
          continue;
        auto start = descriptors.size();
        append_routes(sub, descriptors);
        if (descriptors.size() == start) continue;
        if (!direct) {
          // The worker is still running. If a new eventfd is unavailable, leave
          // the routes to it and use the ordinary condition-variable wait.
          if (local.worker_fd < 0) local.worker_fd = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC);
          if (local.worker_fd < 0) {
            descriptors.resize(start);
            continue;
          }
          competing = true;
        }
        starts.emplace_back(start, sub);
      }
    }
    if (!starts.empty()) {
      descriptors.push_back({-1, POLLIN, 0});
      std::optional<ScopedWaiter> interest;
      const int fd = competing ? local.worker_fd : local.signal.attach();
      if (competing) interest.emplace(*s, subs, local.changed, fd);
'''+s[end:]
s=s.replace('auto & changed = static_cast<LocalWaitSet *>(set)->changed;', 'auto & changed = local.changed;')
p.write_text(s)
p=src/'rmw_agnocast.hpp'
s=p.read_text().replace('/// Append the native notification descriptors for a directly polled subscription.\nbool is_direct_reader(void * sub);','''/// A direct reader depends on polling because it has no independent worker.
bool is_direct_reader(void * sub);
/// Append routes only for direct readers or worker readers eligible for executor acquisition.''')
p.write_text(s)
p=src/'endpoints.hpp'
p.write_text(p.read_text().replace('  std::atomic<bool> worker_only{};', '''  // Once a callback is installed, keep admission off waiting executor threads.
  std::atomic<bool> worker_only{};'''))
