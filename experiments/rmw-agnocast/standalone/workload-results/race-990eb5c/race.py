"""Modify only the disposable dual-receive overlay."""
from pathlib import Path

root = Path(__file__).parent / 'rmw_agnocast/src'
def edit(name, *changes):
    path = root / name
    text = path.read_text()
    for old, new in changes:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    path.write_text(text)

edit('rmw_agnocast.hpp',
     ('std::condition_variable & changed;', '''std::condition_variable & changed;
    int wake_fd;
    std::thread::id thread;'''),
     ('if (!reader || waiter->watches(reader)) waiter->changed.notify_one();',
      '''if (reader && !waiter->watches(reader)) continue;
      if (waiter->wake_fd < 0) {
        waiter->changed.notify_one();
      } else if (waiter->thread != std::this_thread::get_id()) {
        // An executor doing admission will check the queue before it can sleep.
        while (eventfd_write(waiter->wake_fd, 1) < 0 && errno == EINTR) {}
      }'''))
edit('context.cpp',
     ('#include <algorithm>', '#include <algorithm>\n#include <optional>'),
     ('std::condition_variable & changed)\n  : context(ctx), waiter{subs, changed}',
      '''std::condition_variable & changed,
               int wake_fd = -1)
  : context(ctx), waiter{subs, changed, wake_fd, std::this_thread::get_id()}'''),
     ('  WaitSignal signal;', '''  WaitSignal signal;
  int race_fd = -1;
  ~LocalWaitSet() { if (race_fd >= 0) close(race_fd); }'''),
     ('if (subs->subscriber_count == 1) append_routes(sub, descriptors);',
      '''if (subs->subscriber_count == 1 && (!timeout || timeout->sec || timeout->nsec)
            && !active()) append_routes(sub, descriptors);'''),
     ('      int fd = local.signal.attach();', '''      std::optional<ScopedWaiter> interest;
      int fd;
      if (starts.size() == 1 && !is_direct_reader(starts.front().second)) {
        if (local.race_fd < 0) local.race_fd = eventfd(0, EFD_NONBLOCK | EFD_CLOEXEC);
        fd = local.race_fd;
        if (fd >= 0) interest.emplace(*s, subs, local.changed, fd);
      } else {
        fd = local.signal.attach();
      }'''))
edit('reader.cpp',
     ('  reader.transport.acquire_ready(descriptors, count);',
      '''  try {
    reader.transport.acquire_ready(descriptors, count);
  } catch (...) {
    if (reader.direct) throw;
    reader.fail(std::current_exception());
  }'''))
