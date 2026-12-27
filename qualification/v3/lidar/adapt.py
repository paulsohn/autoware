"""Reuse the frozen fixture's generator, membership, metadata and byte checks."""
from pathlib import Path

s = Path("/seed/fixture.cpp").read_text()


def replace(old, new):
    global s
    if s.count(old) != 1:
        raise ValueError(old)
    s = s.replace(old, new)


replace("const int sets = sustained ? 600 : extended ? 104 : recorder_live ? 60 : (isolation ? 32 : 24);",
        'const int sets = std::stoi(std::getenv("GROUPS_COUNT"));')
replace("inputs[seq].push_back(cloud(seq, sensor));\n  }", """{
        const auto before = Clock::now();
        inputs[seq].push_back(cloud(seq, sensor));
        prep[seq] += std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-before).count();
      }
  }""")
replace("std::vector<std::vector<Cloud>> inputs(sets);", """std::vector<std::vector<Cloud>> inputs(sets);
  std::vector<int64_t> prep(sets), sent(sets);""")
replace("if (extended || sustained || recorder_live) inputs[seq].clear();",
        "sent[seq] = node->now().nanoseconds() - stamps[seq];")
replace('std::ofstream out(directory / "stamps.tmp");', """
  std::ofstream timings(directory / "source.csv");
  for (int i = 0; i < sets; ++i)
    timings << stamps[i] << ',' << prep[i] << ',' << top_release_ns[i] << ',' << sent[i] << '\\n';
  timings.close();
  std::ofstream out(directory / "stamps.tmp");""")
s = s[:s.index("  rclcpp::spin(node);")] + """
  wait_finished();
  return 0;
}

void sink(rclcpp::Node::SharedPtr node)
{
  const char * directory = std::getenv("PIPELINE_DIR");
""" + s[s.index('  const bool jitter = directory &&'):]
replace("std::map<int64_t, int64_t> arrival;", """std::map<int64_t, int64_t> arrival, readable;
  const bool shared = std::getenv("SINK_VIEW");
  int views = 0;""")
start = s.index("#ifdef SYNC_NATIVE", s.index("auto receive ="))
end = s.index("  std::array<std::map", start)
s = s[:start]+"""
  // Stop the first timer as soon as bytes are accessible. Never pin a shared
  // payload in the verifier's map of all clouds.
#ifdef SYNC_NATIVE
  auto sub = agnocast::create_subscription<Cloud>(node.get(), "/output", qos,
    [&](native_sync::Loan loan) {
      const auto stamp = rclcpp::Time(loan->header.stamp).nanoseconds();
      const auto & bytes = static_cast<const std::vector<uint8_t> &>(loan->data);
      check(bytes.size() == loan->row_step, "native byte count");
      readable[stamp] = node->now().nanoseconds() - stamp;
      ++views;
      receive(native_sync::cpu_copy(std::move(loan)));
    });
#else
  rclcpp::SubscriptionOptions options;
  if (shared) options.acceptable_buffer_backends = agnocast_buffer::backend;
  auto sub = node->create_subscription<Cloud>("/output", qos, [&](Cloud::ConstSharedPtr c) {
    const auto stamp = rclcpp::Time(c->header.stamp).nanoseconds();
    const auto owner = agnocast_buffer::try_share(c->data);
    check(bool(owner) == shared, "wrong sink storage");
    if (!owner) check(c->data.get_backend_type() == "cpu", "expected CPU payload");
    const auto & bytes = owner ? *owner : static_cast<const std::vector<uint8_t> &>(c->data);
    check(bytes.size() == c->row_step, "ROS byte count");
    readable[stamp] = node->now().nanoseconds() - stamp;
    if (owner) {
      ++views;
      received.at(n_received++) = reinterpret_cast<uintptr_t>(bytes.data());
      auto local = std::make_shared<Cloud>(*c);
      check(local->data.get_backend_type() == "cpu" && local->data.data() != bytes.data(),
            "verification copy still aliases the loan");
      receive(local);
    } else {
      receive(c);
    }
  }, options);
#endif
""" + s[end:]
replace('  clouds.clear();\n  rclcpp::shutdown();', """  std::ofstream timings(std::filesystem::path(directory) / "sink.csv");
  for (auto stamp : stamps)
    timings << stamp << ',' << readable.at(stamp) << ',' << arrival.at(stamp) << '\\\\n';
  std::fprintf(stderr, "sink_input views=%d cpu=%d\\\\n", views, sets-views);
  clouds.clear();""".replace("\\\\", "\\"))
Path("fixture.hpp").write_text(s)
