"""Extend the generated Path probe without changing the staged comparison."""
from pathlib import Path
import shutil

here = Path(__file__).parent
src = Path("scoped/probe")
shutil.copytree("path-probe", src, dirs_exist_ok=True)
shutil.copyfile(here / "experiment.hpp", src / "experiment.hpp")
with (src / "CMakeLists.txt").open("a") as cmake:
    cmake.write("\ntarget_link_libraries(ros_path agnocastlib::agnocast)\n")

probe = src / "sample.cpp"
s = '#include "experiment.hpp"\n' + probe.read_text()
s = s.replace("  std::array<Sample,frames>", """
  const bool scoped = std::getenv("SCOPED");
  const bool worker = std::getenv("WORKER");
  const bool replace = std::getenv("REPLACE");
  if (worker && stage == 0) {
    try {
      fill_shared([] { throw 1; });
    } catch (int) {}
    require(agnocast_get_borrowed_publisher_num() == 0);
  }
  std::array<Sample,frames>""")
i = s.index("#ifdef NATIVE", s.index("auto loan=pub->borrow_loaned_message();"))
j = s.index("  };", i)
s = s[:i] + """
    auto finish = [&, message = std::move(loan)]() mutable {
      auto & value = message.get();
      auto populate = [&] { fill(value, i, size); };
      if (scoped) fill_shared(populate);
      else populate();
      if (replace) {
        // Keep the vector and last string in the pool. Only one middle
        // element now refers to a private allocation.
        std::string local(80, 'A' + i % 26);
        require(!agnocast::is_in_local_mempool(local.data(), local.size()));
        value.poses.at(size / 2).header.frame_id.swap(local);
      }
      if (worker) require(agnocast_get_borrowed_publisher_num() == 0);
      row.output = reinterpret_cast<uintptr_t>(&value);
      row.data_out = storage(value);
      row.label = reinterpret_cast<uintptr_t>(value.poses.back().header.frame_id.data());
      row.publish = now();
      pub->publish(std::move(message));
      row.done = now();
      if (worker) require(agnocast_get_borrowed_publisher_num() == 0);
    };
    if (worker) {
      require(agnocast_get_borrowed_publisher_num() == 0);
      std::thread other(std::move(finish));
      other.join();
    } else {
      finish();
    }
""" + s[j:]
probe.write_text(s)
