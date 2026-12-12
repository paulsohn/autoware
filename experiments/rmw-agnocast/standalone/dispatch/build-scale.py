"""Recompile the Path fixture with extra silent subscriptions in one or two CIE groups."""
from pathlib import Path
import shlex
import subprocess
import sys

root = Path('/ws')
build = root / 'build/standalone/release-cie/probe'
target = Path('CMakeFiles/path_benchmark.dir')
src = root / 'src/agnocast_rmw_loan_probe'
variant, = sys.argv[1:]
assert variant in ('scaling', 'groups', 'events')
out = root / 'build/dispatch' / variant
out.mkdir()
text = (src / 'path_benchmark.cpp').read_text()
marker = '  check(sub->can_loan_messages(), "CIE reader cannot loan");'
assert text.count(marker) == 1
addition = r'''
  const int count = std::stoi(std::getenv("PATH_IDLE_COUNT"));
  std::vector<rclcpp::Subscription<Path>::SharedPtr> idle;
  for (int i = 0; i < count; ++i) {
    idle.push_back(node->create_subscription<Path>(
      "/path_idle_" + std::to_string(i), 4,
      [](Path::ConstSharedPtr) { throw std::runtime_error("unexpected idle message"); }));
  }
  std::fprintf(stderr, "idle_subscriptions=%zu\n", idle.size());'''
if variant == 'events':
    # Sensitivity check only. Preserve defaults on the active stream.
    addition = r'''
  const int count = std::stoi(std::getenv("PATH_IDLE_COUNT"));
  rclcpp::SubscriptionOptions options;
  options.use_default_callbacks = std::string(std::getenv("PATH_EVENTS")) == "defaults";
  std::vector<rclcpp::Subscription<Path>::SharedPtr> idle;
  size_t handlers = 0;
  for (int i = 0; i < count; ++i) {
    idle.push_back(node->create_subscription<Path>(
      "/path_idle_" + std::to_string(i), 4,
      [](Path::ConstSharedPtr) { throw std::runtime_error("unexpected idle message"); }, options));
    handlers += idle.back()->get_event_handlers().size();
  }
  std::fprintf(stderr, "idle_handlers=%zu\n", handlers);
  std::fprintf(stderr, "idle_subscriptions=%zu\n", idle.size());'''
if variant == 'groups':
    # Retain one extra subscriber in the second group in both arms so CIE
    # allocates the same workers even when all 64 test readers share the hot group.

    addition = r'''
  const int count = std::stoi(std::getenv("PATH_IDLE_COUNT"));
  auto hot = node->get_node_base_interface()->get_default_callback_group();
  auto other = node->create_callback_group(rclcpp::CallbackGroupType::MutuallyExclusive);
  const bool split = std::string(std::getenv("PATH_LAYOUT")) == "split";
  auto verify = [](const auto & group, const auto & reader) {
    auto found = group->find_subscription_ptrs_if([&](const auto & p) { return p == reader; });
    check(found == reader, "unexpected callback group");
  };
  verify(hot, sub);
  std::vector<rclcpp::Subscription<Path>::SharedPtr> idle;
  for (int i = 0; i <= count; ++i) {
    rclcpp::SubscriptionOptions options;
    if (i == count || split) options.callback_group = other;
    idle.push_back(node->create_subscription<Path>(
      "/path_idle_" + std::to_string(i), 4,
      [](Path::ConstSharedPtr) { throw std::runtime_error("unexpected idle message"); }, options));
    verify(i == count || split ? other : hot, idle.back());
  }
  std::fprintf(stderr, "layout=%s\n", split ? "split" : "shared");
  std::fprintf(stderr, "idle_subscriptions=%zu\n", idle.size());'''
text = text.replace(marker, marker + addition)
source = out / 'path_benchmark.cpp'
source.write_text(text)
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args and '-DPATH_BENCH_CIE' in args
link = shlex.split((build / target / 'link.txt').read_text())
obj = out / 'path_benchmark.cpp.o'
subprocess.run([link[0], '-I' + str(src), *args, '-c', source, '-o', obj], cwd=build, check=True)
link[link.index(str(target / obj.name))] = str(obj)
link[link.index('-o') + 1] = str(out / 'path_benchmark')
link = [a.replace(f'={target}/link.d', f'={out}/link.d') for a in link]
subprocess.run(link, cwd=build, check=True)
