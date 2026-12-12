// Replace only the private CIE reader. The original Receiver checks payloads,
// ordering and retained loans, and stops the executor on the final sample.
  Executor exec;
  Receiver<Path::ConstSharedPtr, Executor> receiver{exec};
  std::atomic<size_t> delivered{0};
  std::thread::id data_worker, timer_worker, match_worker;
  uint64_t cpu = 0, worker_cpu = 0, calls = 0, worker_calls = 0, bytes = 0;
  auto ns = [](clockid_t id) {
    timespec t{};
    check(clock_gettime(id, &t) == 0, "CPU clock unavailable");
    return uint64_t(t.tv_sec) * 1000000000 + t.tv_nsec;
  };
  auto sub = node->create_subscription<Path>(
    topic, 4, [&](Path::ConstSharedPtr msg) {
      // Snapshot before the last callback shuts down the context.
      const size_t n = receiver.count + 1;
      if (n == 10 || n == frames) {
        if (n == 10) data_worker = std::this_thread::get_id();
        check(data_worker == std::this_thread::get_id(), "data worker changed");
        cpu = ns(CLOCK_PROCESS_CPUTIME_ID) - cpu;
        worker_cpu = ns(CLOCK_THREAD_CPUTIME_ID) - worker_cpu;
        if (allocation_snapshot) {
          uint64_t process, worker, requested;
          allocation_snapshot(&process, &worker, &requested);
          calls = process - calls;
          worker_calls = worker - worker_calls;
          bytes = requested - bytes;
        }
      }
      receiver.receive(std::move(msg));
      delivered.store(n);
    });
  check(sub->can_loan_messages(), "CIE reader cannot loan");
  auto auxiliary = node->create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
  int matches = 0;
  std::vector<rclcpp::Subscription<Path>::SharedPtr> idle;
  for (int i = 0; i < 64; ++i) {
    rclcpp::SubscriptionOptions options;
    if (i >= 48) options.callback_group = auxiliary;
    if (i == 0) {
      options.event_callbacks.matched_callback = [&](auto & status) {
        match_worker = std::this_thread::get_id();
        const int expected = matches % 2 == 0 ? 1 : 0;
        check(status.current_count == expected &&
              status.current_count_change == (expected ? 1 : -1), "wrong match transition");
        ++matches;
      };
    }
    idle.push_back(node->create_subscription<Path>(
      "/path_idle_" + std::to_string(i), 4,
      [](Path::ConstSharedPtr) { throw std::runtime_error("unexpected idle sample"); }, options));
    check(idle.back()->get_event_handlers().size() == (i == 0 ? 3u : 2u), "handler count");
  }

  // Churn one endpoint after every third frame, starting at the warmup boundary.
  rclcpp::PublisherOptions options;
  options.callback_group = auxiliary;
  rclcpp::Publisher<Path>::SharedPtr transient;
  size_t changes = 0;
  auto timer = node->create_wall_timer(37ms, [&] {
    if (changes == 16 || delivered.load() < 10 + 3 * changes) return;
    timer_worker = std::this_thread::get_id();
    if (transient) transient.reset();
    else transient = node->create_publisher<Path>("/path_idle_0", 4, options);
    ++changes;
  }, auxiliary);

  rmw_event_t match = rmw_get_zero_initialized_event();
  const bool unread = std::getenv("PATH_UNREAD") != nullptr;
  if (unread) {
    auto handle = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get());
    check(rmw_subscription_event_init(&match, handle, RMW_EVENT_SUBSCRIPTION_MATCHED) ==
          RMW_RET_OK, "register unread status");
  }
  exec.add_node(node);
  receiver.run();
  check(changes == 16 && matches == 16 && !transient, "incomplete endpoint churn");
  check(match_worker == data_worker && timer_worker != data_worker, "worker separation");
  if (unread) {
    rmw_matched_status_t status{};
    bool taken = false;
    check(rmw_take_event(&match, &status, &taken) == RMW_RET_OK && taken &&
          status.total_count == 1, "unread status missing");
    check(rmw_event_fini(&match) == RMW_RET_OK, "match cleanup");
  }
  std::fprintf(stderr,
    "churn changes=%zu matches=%d unread=%d cpu_ns=%lu worker_ns=%lu calls=%lu worker_calls=%lu bytes=%lu\n",
    changes, matches, int(unread), cpu, worker_cpu, calls, worker_calls, bytes);
