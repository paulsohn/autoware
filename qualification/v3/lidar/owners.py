"""Additional lifetime witness for the last group, after the CIE workers exit."""
from pathlib import Path

path = Path("runner.cpp")
s = path.read_text().replace("void wait_finished();", """
std::mutex pin_mutex;
std::vector<std::weak_ptr<const std::vector<uint8_t>>> pins;
void wait_finished();""")
s = s.replace("      const auto stamp = rclcpp::Time(static_cast<Cloud *>(data)->header.stamp).nanoseconds();",
              """      auto owner = agnocast_buffer::try_share(static_cast<Cloud *>(data)->data);
      check(bool(owner), "missing view at take");
      {
        std::lock_guard lock(pin_mutex);
        pins.push_back(owner);
      }
      const auto stamp = rclcpp::Time(static_cast<Cloud *>(data)->header.stamp).nanoseconds();""")
s = s.replace("  rusage usage{};", """  const auto free = std::count_if(pins.begin(), pins.end(), [](auto & p) { return p.expired(); });
  std::fprintf(stderr, "final_views owners=%zu released=%zu\\\\n", pins.size(), size_t(free));
  check(size_t(free) == pins.size(), "unreleased shared owners after graph destruction");
  rusage usage{};""".replace("\\\\", "\\"))
path.write_text(s)
