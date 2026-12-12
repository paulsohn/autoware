"""Relink one private Release executor variant using the existing colcon build."""
from pathlib import Path
import shlex
import subprocess
import sys

root = Path('/ws')
here = Path(__file__).resolve().parent
build = root / 'build/rehearsal-confirm/build/rclcpp'
target = Path('CMakeFiles/rclcpp.dir')
variant = sys.argv[1]
arm = variant.removesuffix('-timed')
if arm not in ('control', 'candidate', 'lean'):
    raise ValueError(variant)
out = root / 'build/dispatch' / variant
out.mkdir(parents=True)
source = out / 'executor.cpp'
source.write_bytes((root / 'src/rclcpp/rclcpp/src/rclcpp/executor.cpp').read_bytes())
if arm != 'control':
    subprocess.run(['patch', source, here / f'{arm}.patch'], check=True)

if arm != variant:
    # Record only the selected subscription path. Flush after dispatch, outside
    # the interval being measured. Never use these builds for end-to-end claims.
    text = source.read_text()
    markers = [
        'this->wait_result_.emplace(wait_set_.wait(timeout));',
        'while (auto subscription = wait_result_->next_ready_subscription()) {',
        'Executor::execute_subscription(const rclcpp::SubscriptionBase::SharedPtr & subscription)\n{',
        'rcl_ret_t ret = rcl_take_loaned_message(',
        'TRACETOOLS_TRACEPOINT(rclcpp_take, static_cast<const void *>(loaned_msg));',
        'subscription->handle_loaned_message(loaned_msg, message_info);',
    ]
    for i, marker in enumerate(markers):
        if text.count(marker) != 1:
            raise ValueError(marker)
        stamp = f'\nstamps[{i}] = std::chrono::steady_clock::now().time_since_epoch().count();\n'
        replacement = marker + stamp if i < 3 else stamp + marker
        if i == 5:
            replacement += r'''
              std::fprintf(stderr, "dispatch %lld %lld %lld %lld %lld %lld\n",
                stamps[0], stamps[1], stamps[2], stamps[3], stamps[4], stamps[5]);'''
        text = text.replace(marker, replacement)
    source.write_text('#include <chrono>\n#include <cstdio>\n'
                      'static thread_local long long stamps[6];\n' + text)

flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
if '-O3' not in args or '-DNDEBUG' not in args:
    raise RuntimeError('Expected the Release rclcpp build')
link = shlex.split((build / target / 'link.txt').read_text())
obj = out / 'executor.o'
subprocess.run([link[0], *args, '-c', source, '-o', obj], cwd=build, check=True)
link[link.index(str(target / 'src/rclcpp/executor.cpp.o'))] = str(obj)
link = [arg.replace('=CMakeFiles/rclcpp.dir/link.d', '=' + str(out / 'link.d')) for arg in link]
link[link.index('-o') + 1] = str(out / 'librclcpp.so')
subprocess.run(link, cwd=build, check=True)
