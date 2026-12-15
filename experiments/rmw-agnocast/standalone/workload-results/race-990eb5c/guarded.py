"""Keep callback-driven subscriptions on workers. Do not wait on a busy receiver."""
from pathlib import Path
root = Path(__file__).parent / 'rmw_agnocast/src'

def edit(file, *changes):
    path = root / file
    s = path.read_text()
    for before, after in changes:
        assert s.count(before) == 1, before
        s = s.replace(before, after)
    path.write_text(s)

edit('endpoints.hpp', ('std::atomic<bool> direct{};', '''std::atomic<bool> direct{};
  std::atomic<bool> worker_only{};'''))
edit('rmw.cpp', ('  r.callback = callback;', '''  if (callback) r.worker_only = true;
  r.callback = callback;'''))
edit('reader.cpp',
     ('  reader.transport.append_routes(descriptors);',
      '''  if (reader.direct || (!reader.worker_only && !reader.deadline && !reader.admission_loss))
    reader.transport.append_routes(descriptors);'''),
     ('void rmw_agnocast::acquire_routes', 'bool rmw_agnocast::acquire_routes'),
     ('    reader.transport.acquire_ready(descriptors, count);',
      '''    if (reader.worker_only) return false;
    return reader.transport.acquire_ready(descriptors, count, !reader.direct);'''),
     ('    reader.fail(std::current_exception());','    reader.fail(std::current_exception());\n    return true;'))
edit('rmw_agnocast.hpp', ('void acquire_routes(', 'bool acquire_routes('))
edit('transport.hpp',
     ('void acquire_ready(const pollfd * descriptors, size_t count);',
      'bool acquire_ready(const pollfd * descriptors, size_t count, bool opportunistic = false);'),
     ('void drain(const pollfd * descriptors);',
      'bool drain(const pollfd * descriptors, bool opportunistic = false);'))
edit('transport.cpp',
     ('void TransportReader::drain(const pollfd * descriptors)',
      'bool TransportReader::drain(const pollfd * descriptors, bool opportunistic)'),
     ('  std::lock_guard lock(worker_->acquire_mutex);',
      '''  std::unique_lock lock(worker_->acquire_mutex, std::defer_lock);
  if (opportunistic) {
    if (!lock.try_lock() || reader_.worker_only) return false;
  } else {
    lock.lock();
  }'''),
     ('  }\n}\n\nvoid TransportReader::acquire()', '  }\n  return true;\n}\n\nvoid TransportReader::acquire()'),
     ('void TransportReader::acquire_ready(const pollfd * descriptors, size_t count)',
      'bool TransportReader::acquire_ready(const pollfd * descriptors, size_t count, bool opportunistic)'),
     ('  drain(descriptors);', '  return drain(descriptors, opportunistic);'))
edit('context.cpp',
     ('            acquire_routes(starts[i].second, descriptors.data() + first, stop - first);',
      '''            bool readable = false;
            for (size_t j = first; j < stop; ++j)
              if (descriptors[j].revents & POLLIN) readable = true;
            if (readable && !acquire_routes(starts[i].second, descriptors.data() + first, stop - first)) {
              // Another receiver owns admission. Sleep on the queue signal for
              // the rest of this wait instead of polling a still-readable route.
              for (size_t j = first; j < stop; ++j) descriptors[j].fd = -1;
            }'''))
