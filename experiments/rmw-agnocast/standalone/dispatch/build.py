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
prefetch = arm == 'prefetch'
inventory = arm == 'ownership' or (prefetch and arm != variant)
release_trace = inventory or arm in ('release', 'release-direct')
if release_trace:
    if arm == variant:
        raise ValueError('Release tracing requires a timed build')
    arm = 'direct' if arm == 'release-direct' else 'control'
if arm not in ('control', 'candidate', 'lean', 'direct', 'prefetch'):
    raise ValueError(variant)
out = root / 'build/dispatch' / variant
out.mkdir(parents=True)
source = out / 'executor.cpp'
source.write_bytes((root / 'src/rclcpp/rclcpp/src/rclcpp/executor.cpp').read_bytes())
if arm == 'direct':
    header = Path('rclcpp/wait_set_policies/sequential_synchronization.hpp')
    (out / header).parent.mkdir(parents=True)
    (out / header).write_bytes((root / 'src/rclcpp/rclcpp/include' / header).read_bytes())
    subprocess.run(['patch', out / header, here / 'direct.patch'], check=True)
elif arm != 'control' and not prefetch:
    subprocess.run(['patch', source, here / f'{arm}.patch'], check=True)

if inventory:
    header = Path('rclcpp/wait_set_policies/dynamic_storage.hpp')
    (out / header).parent.mkdir(parents=True)
    text = (root / 'src/rclcpp/rclcpp/include' / header).read_text()
    for marker, addition in (
        ('lock_all_waitables(waitables_, shared_waitables_);', (here / 'ownership.inc').read_text()),
        ('reset_all(shared_subscriptions_);', 'path_mark("subs_done", 0, 0);'),
        ('reset_all(shared_services_);', 'path_mark("other_done", 0, 0);'),
    ):
        assert text.count(marker) == 1
        text = text.replace(marker, marker + '\n' + addition)
    (out / header).write_text(
        '#include <cstdio>\n#include <set>\n#include "rclcpp/event_handler.hpp"\n'
        'extern "C" void path_mark(const char *, int64_t, uintptr_t);\n' + text)

if prefetch:
    header = Path('rclcpp/wait_set_policies/dynamic_storage.hpp')
    (out / header).parent.mkdir(parents=True, exist_ok=True)
    original = out / header if inventory else root / 'src/rclcpp/rclcpp/include' / header
    text = original.read_text()
    marker = '    reset_all(shared_subscriptions_);'
    assert text.count(marker) == 1
    text = text.replace(marker, """    // Probe whether fetching handler objects before resets hides some
    // cache misses. Do not rely on a particular control-block layout.
    for (const auto & entry : shared_waitables_) {
      __builtin_prefetch(entry.waitable.get());
    }
""" + marker)
    (out / header).write_text(text)

if release_trace:
    # Mark the scope exit around the original release without extending any lifetimes.
    header = Path('rclcpp/wait_set_template.hpp')
    (out / header).parent.mkdir(exist_ok=True, parents=True)
    text = (root / 'src/rclcpp/rclcpp/include' / header).read_text()
    old = 'RCPPUTILS_SCOPE_EXIT({this->storage_release_ownerships();});'
    assert text.count(old) == 1
    text = text.replace(old, """RCPPUTILS_SCOPE_EXIT({
      path_mark("release", 0, 0);
      this->storage_release_ownerships();
      path_mark("released", 0, 0);
    });""")
    old = 'switch (wait_result_kind) {'
    assert text.count(old) == 1
    text = text.replace(old, 'path_mark("result", 0, 0);\n        ' + old)
    (out / header).write_text(
        '#include <stdint.h>\nextern "C" void path_mark(const char *, int64_t, uintptr_t);\n' + text)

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
if arm == 'direct' or release_trace or prefetch:
    args.insert(0, '-I' + str(out))
if '-O3' not in args or '-DNDEBUG' not in args:
    raise RuntimeError('Expected the Release rclcpp build')
link = shlex.split((build / target / 'link.txt').read_text())
obj = out / 'executor.o'
subprocess.run([link[0], *args, '-c', source, '-o', obj], cwd=build, check=True)
link[link.index(str(target / 'src/rclcpp/executor.cpp.o'))] = str(obj)
link = [arg.replace('=CMakeFiles/rclcpp.dir/link.d', '=' + str(out / 'link.d')) for arg in link]
link[link.index('-o') + 1] = str(out / 'librclcpp.so')
subprocess.run(link, cwd=build, check=True)
