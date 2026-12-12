// One active direct subscription per reader. Only a data return advances the
// sequence, so guard wakeups and event notifications cannot shift the blocks.
struct ScanSchedule
{
  std::string order = std::getenv("PATH_ORDER");
  unsigned frames = 0;
  char choices[61]{};

  char policy() const
  {
    if (order == "reverse") return (frames / 5) % 2 ? 's' : 'f';
    if (order == "forward") return (frames / 5) % 2 ? 'f' : 's';
    return order[(frames / 5) % order.size()];
  }

  void record(bool pending)
  {
    if (frames >= 60) std::abort();
    choices[frames] = pending ? std::toupper(policy()) : policy();
    ++frames;
  }

  ~ScanSchedule()
  {
    if (frames) std::fprintf(stderr, "scan_choices=%s\n", choices);
  }
};
