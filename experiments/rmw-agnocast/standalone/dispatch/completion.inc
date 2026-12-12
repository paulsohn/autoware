  // Sample at the ends of the input stream, never on the callback path.
  auto cpu_ns = [](clockid_t clock) {
    timespec t{};
    check(clock_gettime(clock, &t) == 0, "CPU clock unavailable");
    return int64_t(t.tv_sec) * 1000000000 + t.tv_nsec;
  };
  auto threads = [] {
    std::map<int, int64_t> times;
    for (const auto & task : std::filesystem::directory_iterator("/proc/self/task")) {
      int64_t runtime;
      std::ifstream in(task.path() / "schedstat");
      check(bool(in >> runtime), "missing scheduler runtime");
      times.emplace(std::stoi(task.path().filename().string()), runtime);
    }
    return times;
  };
  const auto start_threads = threads();
  const auto start_process = cpu_ns(CLOCK_PROCESS_CPUTIME_ID);
  const auto start_spin = cpu_ns(CLOCK_THREAD_CPUTIME_ID);
