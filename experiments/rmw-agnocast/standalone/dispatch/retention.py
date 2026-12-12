"""Move the existing point checks into the callback in both retention arms."""


def reader(text, cpu=False):
    start = text.index('    std::map<int, unsigned> offsets;')
    shape = text[text.index('      if (c.width !=', start):text.index('      if (route_pilot)', start)]
    points = text[text.index('      for (int part = 0;', start):text.index('    if (!has_info)', start)]
    text = text[:start] + '''    check(sequence.at(stamp) == seq, "unexpected group order");
    const auto & offsets = verified.at(stamp);
''' + text[text.index('    if (!has_info)', start):]
    marker = '  auto receive = [&](Cloud::ConstSharedPtr c) {'
    text = text.replace(marker, '''  check(directory && !extended && !jitter && !regions && !route_pilot && sets == 24,
        "retention probe needs the standard three-LiDAR fixture");
  const bool hold = std::string(std::getenv("SYNC_SINK_BACKEND")) == "hold";
  std::map<int64_t, std::map<int, unsigned>> verified;
  std::map<int64_t, int> sequence;
  std::vector<uintptr_t> addresses(sets);
  std::vector<std::weak_ptr<const std::vector<uint8_t>>> owners(sets);
  auto verify_payload = [&](const Cloud & c, int seq, int64_t stamp) {
    check(seq < sets && c.data.get_backend_type() == "agnocast_host_view", "expected view");
    const auto & backend = dynamic_cast<const rmw_agnocast::HostCloudView &>(*c.data.get_impl());
    const auto & bytes = backend.bytes();
    addresses.at(seq) = reinterpret_cast<uintptr_t>(bytes.data());
    owners.at(seq) = backend.owner();
    sequence.emplace(stamp, seq);
    auto & offsets = verified[stamp];
    const int first = 0, count = seq % 2 ? 2 : 3;
    const char * kind = count == 3 ? "full" : "partial";
''' + shape + points.rstrip()[:-1] + '''};
''' + marker)
    if cpu:
        # CPU payloads have no view owner. Track the receiving message itself.
        begin = text.index('    check(seq < sets && c.data.get_backend_type()')
        end = text.index('    sequence.emplace(stamp, seq);', begin)
        text = text[:begin] + '''    check(seq < sets && c.data.get_backend_type() == "cpu", "expected CPU copy");
    const auto & bytes = static_cast<const std::vector<uint8_t> &>(c.data);
    addresses.at(seq) = reinterpret_cast<uintptr_t>(bytes.data());
''' + text[end:]
        text = text.replace('std::weak_ptr<const std::vector<uint8_t>>', 'std::weak_ptr<const Cloud>')
    marker = '    ++cloud_count;'
    if cpu:
        text = text.replace(marker, '    owners.at(cloud_count.load()) = c;\n' + marker)
    assert text.count(marker) == 1
    text = text.replace(marker, '''    verify_payload(*c, cloud_count.load(), stamp);
    if (!hold) clouds.at(stamp).reset();
''' + marker)
    marker = '  size_t counted_clouds = 0'
    return text.replace(marker, '''  size_t live = 0;
  std::set<uintptr_t> unique;
  for (int i = 0; i < sets; ++i) {
    live += !owners[i].expired();
    check(addresses[i] != 0, "no payload");
    unique.insert(addresses[i]);
  }
  std::cout << "retention live=" << live << " unique=" << unique.size() << std::endl;
  check(live == (hold ? size_t(sets) : 0u), "unexpected retained owners");
''' + marker)
