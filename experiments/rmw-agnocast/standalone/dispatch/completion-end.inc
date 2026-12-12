  const auto spin_ns = cpu_ns(CLOCK_THREAD_CPUTIME_ID) - start_spin;
  const auto process_ns = cpu_ns(CLOCK_PROCESS_CPUTIME_ID) - start_process;
  std::cout << "receiver_cpu," << getpid() << "," << spin_ns << "," << process_ns << std::endl;
  for (auto [tid, runtime] : threads()) {
    if (start_threads.count(tid))
      std::cout << "thread_cpu," << tid << "," << runtime - start_threads.at(tid) << std::endl;
  }
