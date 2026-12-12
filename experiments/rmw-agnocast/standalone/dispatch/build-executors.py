"""Build a private executor comparison from the paired verifier."""
from pathlib import Path
import shlex
import subprocess

root = Path('/ws/build/dispatch/universe')
base = root / 'completion-pair'
out = root / 'executors'
out.mkdir()
text = (base / 'fixture.cpp').read_text()


def edit(old, new):
    global text
    assert text.count(old) == 1, old
    text = text.replace(old, new)


text = '#include <callback_isolated_executor/callback_isolated_executor.hpp>\n' + text
edit('  int64_t pending = 0;', '''  // Each group serializes its own callbacks. Immediate verification only
  // touches cloud state. Deferred verification joins both groups under
  // the lock and keeps the private buffer reserved until checks finish.
  std::mutex join_mutex;
  std::map<int64_t, int64_t> points_done, info_done;
  std::map<int64_t, pid_t> cloud_tid, info_tid;
  int64_t pending = 0;''')
edit('    check(!pending,', '''    std::unique_lock<std::mutex> guard(join_mutex, std::defer_lock);
    if (defer) guard.lock();
    check(!pending,''')
edit('    const auto readable =', '''    if (guard.owns_lock()) guard.unlock();
    const auto readable =''')
edit('    verify_payload(*c, cloud_count.load(), stamp);', '''    cloud_tid[stamp] = gettid();
    if (defer) guard.lock();
    verify_payload(*c, cloud_count.load(), stamp);''')
edit('    };\n  auto receive =', '''    points_done.emplace(stamp, node->now().nanoseconds() - stamp);
  };
  auto receive =''')
edit('  if (view) options.acceptable_buffer_backends', '''  options.callback_group = node->create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive, false);
  if (view) options.acceptable_buffer_backends''')
edit('  auto status = node->create_subscription<Info>', '''  rclcpp::SubscriptionOptions info_options;
  info_options.callback_group = node->create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive, false);
  auto status = node->create_subscription<Info>''')
edit('    const auto seen = node->now().nanoseconds();', '''    const auto seen = node->now().nanoseconds();
    const auto stamp = rclcpp::Time(m->header.stamp).nanoseconds();
    info_tid[stamp] = gettid();
    std::unique_lock<std::mutex> guard(join_mutex, std::defer_lock);
    if (defer) guard.lock();''')
edit('    check_points(rclcpp::Time(m->header.stamp).nanoseconds());\n    ++info_count;\n  });',
     '''    info_done.emplace(stamp, node->now().nanoseconds() - stamp);
    if (defer) check_points(stamp);
    ++info_count;
  }, info_options);''')
start = text.index('  rclcpp::executors::SingleThreadedExecutor executor;', text.index('  auto status ='))
end = text.index('#endif', start)
text = text[:start] + '''  const std::string kind = std::getenv("SYNC_RECEIVER_EXECUTOR");
  std::shared_ptr<rclcpp::Executor> executor;
  if (kind == "single") executor = std::make_shared<rclcpp::executors::SingleThreadedExecutor>();
  else if (kind == "two") executor = std::make_shared<rclcpp::executors::MultiThreadedExecutor>(
    rclcpp::ExecutorOptions{}, 2);
  else if (kind == "cie") executor = std::make_shared<CallbackIsolatedExecutor>();
  else throw std::runtime_error("unknown receiver executor");
  std::cout << "receiver_executor=" << kind << std::endl;
  executor->add_callback_group(options.callback_group, node->get_node_base_interface());
  executor->add_callback_group(info_options.callback_group, node->get_node_base_interface());
  std::thread worker([&] { executor->spin(); });
  auto spin_until = [](Clock::time_point end) { std::this_thread::sleep_until(end); };
''' + text[end:]
edit('  check(!pending && verified.size()', '''  check(cloud_count.load() == size_t(sets) && info_count.load() == size_t(sets), "missing callbacks");
  check(!pending && verified.size()''')
edit('#ifdef SYNC_NATIVE\n  executor.cancel();\n  worker.join();\n#endif', '''  rclcpp::shutdown();
  worker.join();''')
edit('  clouds.clear();\n  rclcpp::shutdown();', '  clouds.clear();')
edit('    std::cout << "metadata,"', '''    std::cout << "work," << seq << "," << points_done.at(stamp) << "," << info_done.at(stamp)
              << "," << cloud_tid.at(stamp) << "," << info_tid.at(stamp) << std::endl;
    std::cout << "metadata,"''')
(out / 'fixture.cpp').write_text(text)
launch = (base / 'sink.launch.py').read_text()
assert launch.count(str(base)) == 1
(out / 'sink.launch.py').write_text(launch.replace(str(base), str(out)))

build = Path('/ws/build/universe-pipeline/obj/universe_sync_benchmark')
target = build / 'CMakeFiles/sync_fixture.dir'
flags = dict(line.split(' = ', 1) for line in (target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args and '-DNDEBUG' in args
cie = Path('/ws/build/standalone/release-cie/install')
link = shlex.split((target / 'link.txt').read_text())
obj = out / 'fixture.cpp.o'
subprocess.run([link[0], *args, '-I/ws/src/universe_sync_benchmark', '-I/ws/src/rmw_agnocast',
                '-I', cie / 'callback_isolated_executor/include',
                '-I', cie / 'cie_config_msgs/include/cie_config_msgs',
                '-I', cie / 'cie_thread_configurator/include',
                '-c', out / 'fixture.cpp', '-o', obj], cwd=build, check=True)
link[link.index('CMakeFiles/sync_fixture.dir/fixture.cpp.o')] = str(obj)
# Match the existing synchronizer override for CIE announcement history only.
qos, = (build / "CMakeFiles/sync_standalone_cie.dir").rglob("cie_benchmark_qos.cpp.o")
link.insert(link.index(str(obj)), str(qos))
link[link.index('-o') + 1] = str(out / 'sync_fixture')
link = [a.replace('=CMakeFiles/sync_fixture.dir/link.d', f'={out}/link.d') for a in link]
link.extend("-Wl,-rpath-link," + str(cie / name / "lib") for name in ("cie_thread_configurator", "cie_config_msgs"))
link.append(str(cie / 'callback_isolated_executor/lib/libcallback_isolated_executor.so'))
subprocess.run(link, cwd=build, check=True)
