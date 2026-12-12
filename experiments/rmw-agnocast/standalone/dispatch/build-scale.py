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
assert variant in ('churn', 'scaling', 'groups', 'events', 'switch-probe', 'switch-load')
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
if variant in ('events', 'switch-probe', 'switch-load'):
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
if variant == 'switch-load':
    # Publish once. Repeated offered deadline misses exercise real event
    # delivery in the active group without a second stream of data callbacks.
    addition += r'''
  int misses = 0;
  int callbacks = 0;
  rclcpp::PublisherOptions options_deadline;
  options_deadline.event_callbacks.deadline_callback = [&](auto & status) {
    misses += status.total_count_change;
    check(misses == status.total_count, "lost deadline change");
    ++callbacks;
  };
  auto pulse = node->create_publisher<Path>(
    "/path_deadline", rclcpp::QoS(4).deadline(37ms), options_deadline);
  auto first = pulse->borrow_loaned_message();
  pulse->publish(std::move(first));'''
    end = '  receiver.run();'
    index = text.index(end, text.index(marker))
    text = text[:index] + end + r'''
  check(callbacks >= 100, "insufficient deadline traffic");
  std::fprintf(stderr, "deadline_callbacks=%d misses=%d\n", callbacks, misses);''' + text[index + len(end):]
if variant == 'switch-probe':
    # A raw match handle is outside CIE's wait set. Its unread status forces
    # the conservative scan without changing the graph or adding callbacks.
    addition += r'''
  rmw_event_t match = rmw_get_zero_initialized_event();
  const bool busy = std::string(std::getenv("PATH_BUSY")) == "1";
  if (busy) {
    auto handle = rcl_subscription_get_rmw_handle(sub->get_subscription_handle().get());
    check(rmw_subscription_event_init(&match, handle, RMW_EVENT_SUBSCRIPTION_MATCHED) ==
          RMW_RET_OK, "register raw match");
  }'''
    end = '  receiver.run();'
    index = text.index(end, text.index(marker))
    text = text[:index] + end + r'''
  if (busy) {
    bool taken = false;
    rmw_matched_status_t status{};
    check(rmw_take_event(&match, &status, &taken) == RMW_RET_OK && taken &&
          status.total_count == 1, "expected one unread match");
    check(rmw_event_fini(&match) == RMW_RET_OK, "match cleanup");
  }''' + text[index + len(end):]
if variant == 'churn':
    here = Path(__file__).resolve().parent
    start = text.index('  Executor exec;', text.index('void cie_reader('))
    end = text.index('\n}', start)
    text = ('#include <cstdint>\nextern "C" void allocation_snapshot(uint64_t *, uint64_t *, '
            'uint64_t *) __attribute__((weak));\n' + text[:start] +
            (here / 'churn.inc').read_text() + text[end:])
else:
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

if variant == 'churn':
    counter = out / 'allocation.o'
    subprocess.run([link[0], *args, '-c', here / 'churn-alloc.cpp', '-o', counter],
                   cwd=build, check=True)
    link.insert(1, str(counter))
    link[link.index('-o') + 1] = str(out / 'counted')
    subprocess.run(link, cwd=build, check=True)
