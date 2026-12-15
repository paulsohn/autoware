"""Experimental one-pipe-per-blocking-wait-set wakeup on Linux."""
from pathlib import Path
root = Path(__file__).parent / 'rmw_agnocast/src'
p = root / 'rmw_agnocast.hpp'
s = p.read_text().replace('std::condition_variable & changed;', 'int signal_fd;')
s = s.replace('waiter->changed.notify_one();', '''{
        // A full pipe already holds a pending wakeup.
        while (write(waiter->signal_fd, "w", 1) < 0 && errno == EINTR) {}
      }''')
p.write_text(s)
p = root / 'context.cpp'
s = '#include <fcntl.h>\n' + p.read_text()
s = s.replace('std::condition_variable & changed)', 'int changed)')
s = s.replace('  std::condition_variable changed;', '''  int ends[2] = {-1, -1};
  ~LocalWaitSet() {
    if (ends[0] >= 0) {
      close(ends[0]);
      close(ends[1]);
    }
  }''')
a = s.index('      auto & changed = static_cast<LocalWaitSet')
b = s.index('    }\n  } catch', a)
s = s[:a] + '''      if (timeout && !timeout->sec && !timeout->nsec) {
        awake = false;
      } else {
        auto & ends = static_cast<LocalWaitSet *>(set)->ends;
        if (ends[0] < 0 && pipe2(ends, O_CLOEXEC | O_NONBLOCK)) {
          RMW_SET_ERROR_MSG("cannot create wait pipe");
          return RMW_RET_ERROR;
        }
        using Clock = std::chrono::steady_clock;
        auto start = Clock::now();
        auto end = Clock::time_point::max();
        if (timeout && timeout->sec < static_cast<uint64_t>(
              std::chrono::duration_cast<std::chrono::seconds>(end - start).count()))
          end = start + std::chrono::seconds(timeout->sec) + std::chrono::nanoseconds(timeout->nsec);
        ScopedWaiter registration(*s, subs, ends[1]);
        pollfd wake{ends[0], POLLIN, 0};
        while (!(awake = active())) {
          timespec ts{};
          if (timeout) {
            auto remaining = end - Clock::now();
            if (remaining <= Clock::duration::zero()) break;
            auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(remaining).count();
            ts = {ns / 1000000000, ns % 1000000000};
          }
          lock.unlock();
          int result = ppoll(&wake, 1, timeout ? &ts : nullptr, nullptr);
          if ((result < 0 && errno != EINTR) ||
              (result > 0 && (wake.revents & (POLLERR | POLLHUP | POLLNVAL)))) {
            RMW_SET_ERROR_MSG("wait pipe failed");
            return RMW_RET_ERROR;
          }
          if (result > 0) {
            char data[256];
            while (read(ends[0], data, sizeof data) < 0 && errno == EINTR) {}
          }
          lock.lock();
        }
      }
''' + s[b:]
p.write_text(s)
