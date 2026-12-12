// One active direct subscription per reader. Only a data return advances the
// sequence, so guard wakeups and event notifications cannot shift the blocks.
struct ScanSchedule
{
  bool reverse = std::string(std::getenv("PATH_ORDER")) == "reverse";
  unsigned frames = 0;
  char choices[61]{};

  bool fast() const
  {
    return ((frames / 5) % 2 != 0) != reverse;
  }

  void record(bool pending)
  {
    if (frames >= 60) std::abort();
    choices[frames] = fast() ? (pending ? 'F' : 'f') : (pending ? 'S' : 's');
    ++frames;
  }

  ~ScanSchedule()
  {
    if (frames) std::fprintf(stderr, "scan_choices=%s\n", choices);
  }
};
