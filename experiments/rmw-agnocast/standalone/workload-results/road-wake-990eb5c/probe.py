from pathlib import Path

p = Path('rmw_agnocast/src/transport.cpp')
s = p.read_text().replace('#include <unistd.h>', '''#include <unistd.h>
#include <fcntl.h>
#include <atomic>
#include <cstdio>''')
s = s.replace('  std::thread thread;', '''  std::thread thread;
  int tid = 0;
  std::atomic<unsigned> attempts[2]{}, samples[2]{}, lost{};
  std::atomic<int> executor{};''')
s = s.replace('  std::vector<pollfd> descriptors;', '''  worker_->tid = gettid();
  std::vector<pollfd> descriptors;''')
s = s.replace('  worker_->thread.join();','''  worker_->thread.join();
  if (auto path = getenv("BENCH_STATS")) {
    auto & w = *worker_;
    const int fd = open(path, O_APPEND | O_CREAT | O_WRONLY, 0644);
    if (fd >= 0) {
      dprintf(fd, "%d,%d,%d,%s,%s,%u,%u,%u,%u,%u\\n", getpid(), w.tid,
        w.executor.load(), reader_.owner_node->name, reader_.topic.c_str(),
        w.attempts[0].load(), w.samples[0].load(), w.attempts[1].load(),
        w.samples[1].load(), w.lost.load());
      close(fd);
    }
  }''')
s = s.replace('  // Several wait sets', '''  ++worker_->attempts[opportunistic];
  // Several wait sets''').replace('reader_.worker_only) return false;', 'reader_.worker_only) { ++worker_->lost; return false; }')
s = s.replace('[this](Loan sample) { reader_.admit', '''[this, opportunistic](Loan sample) {
        ++worker_->samples[opportunistic];
        if (opportunistic) worker_->executor = gettid();
        reader_.admit''')
p.write_text(s)
p = Path('rmw_agnocast/src/reader.cpp')
s = p.read_text().replace('  if (reader.direct || (!reader.worker_only', '''  static const std::string mode = std::getenv("BENCH_MODE") ? std::getenv("BENCH_MODE") : "all";
  if (reader.direct || ((mode == "all" || mode == reader.topic) && !reader.worker_only''')
p.write_text(s)
