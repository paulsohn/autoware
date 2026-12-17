"""Build an application using only ROS APIs, without linking agnocastlib."""
from pathlib import Path
import shutil
import subprocess

here = Path(__file__).parent
src = Path("portable/probe")
shutil.copytree("path-probe", src, dirs_exist_ok=True)
inc = src / "include/rclcpp"
(inc / "detail").mkdir(parents=True, exist_ok=True)
shutil.copyfile(here / "loan_fill.hpp", inc / "detail/loan_fill.hpp")
shutil.copyfile("candidate/install/rclcpp/include/rclcpp/rclcpp/loaned_message.hpp",
                inc / "loaned_message.hpp")
subprocess.run(["patch", "-s", "-p1", "-i", str(here / "client.patch")], cwd=inc, check=True)
cmake = src / "CMakeLists.txt"
s = cmake.read_text().replace("callback_isolated_executor agnocastlib)", "callback_isolated_executor)")
s = s[:s.index('    if(kind STREQUAL')] + '''
    target_include_directories(ros_path BEFORE PRIVATE include)
    target_link_libraries(ros_path ${CMAKE_DL_LIBS})
    install(TARGETS ros_path DESTINATION bin)
  endforeach()
endforeach()
'''
cmake.write_text(s)
probe = src / "sample.cpp"
s = probe.read_text()
i = s.index('    require(pub->can_loan_messages()')
j = s.index('  std::array<Sample,frames>', i)
s = s[:i] + '''    std::cout << argv[5] << " middleware loan=" << pub->can_loan_messages() << std::endl;
  }
#endif
  const bool worker = std::getenv("WORKER");
  const bool replace = std::getenv("REPLACE");
  const bool plain = std::getenv("PLAIN");
  std::ifstream maps("/proc/self/maps");
  std::string paths((std::istreambuf_iterator<char>(maps)), {});
  if (const char * lib = std::getenv("EXPECT_LIB"))
    require(paths.find(std::string(lib) + "/librmw_agnocast.so") != paths.npos);
  else
    require(paths.find("libagnocast") == paths.npos);
  require(paths.find("/work/candidate/install/rclcpp/lib/librclcpp.so") != paths.npos);
  if (worker && stage == 0) {
    auto original = pub->borrow_loaned_message();
    auto moved = std::move(original);
    bool invalid = false;
    try { original.fill([](T &) {}); } catch (const std::logic_error &) { invalid = true; }
    require(invalid);
    bool caught = false;
    try { moved.fill([](T & m) { fill(m, 3, 64); throw 1; }); }
    catch (int) { caught = true; }
    require(caught && moved.is_valid());
    moved.fill([](T & m) { verify(m, 3, 64); });
  }
''' + s[j:]
i = s.index("    if (ordinary)")
j = s.index("  };", i)
s = s[:i] + '''
    auto loan = pub->borrow_loaned_message();
    auto finish = [&, message = std::move(loan)]() mutable {
      if (replace && std::getenv("THROW_ON_WORKER")) {
        // A leaked scope would allocate the later replacement in the pool
        // and incorrectly preserve all three addresses in this test.
        bool caught = false;
        try { message.fill([](T &) { throw 1; }); }
        catch (int) { caught = true; }
        require(caught);
      }
      if (plain) fill(message.get(), i, size);
      else message.fill([&](T & value) { fill(value, i, size); });
      auto & value = message.get();
      if (replace) {
        std::string local(80, 'A' + i % 26);
        value.poses.at(size / 2).header.frame_id.swap(local);
      }
      row.output = reinterpret_cast<uintptr_t>(&value);
      row.data_out = storage(value);
      row.label = reinterpret_cast<uintptr_t>(value.poses.back().header.frame_id.data());
      row.publish = now();
      pub->publish(std::move(message));
      row.done = now();
    };
    if (worker) {
      std::thread other(std::move(finish));
      other.join();
    } else {
      finish();
    }
''' + s[j:]
probe.write_text(s)
