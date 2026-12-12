"""Reuse the bounded-loss fixture and check the wait masks before and after a take."""
from pathlib import Path
import shlex
import subprocess
import sys

here = Path(__file__).resolve().parent
out = Path('/ws/build/dispatch/pending')
build = Path('/ws/build/rehearsal-confirm/contract-probes')
target = Path('CMakeFiles/qos_contract_check.dir')
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args
text = (here.parent / 'qos_contract_check.cpp').read_text()
for marker, before in (
    ('  rmw_message_lost_status_t status{};', (here / 'pending-check.inc').read_text()),
    ('  for (size_t i = 0; i < 256; ++i)', """
  check_count(0);
  check_wait(first, true, true, false);
  check_wait(second, false, true, false);
  require(rmw_take_event(&event, &status, &taken) == RMW_RET_OK &&
          status.total_count_change == 0, "repeat take");
  check_count(0);
  auto loss_wait = std::async(std::launch::async, await_event, second, &event);
  require(loss_wait.wait_for(30ms) == std::future_status::timeout, "stale loss wake");
  pub->publish(msg);
  require(loss_wait.get(), "blocked loss wait");
  wait_until([&] { return rejected == 17; }, "second overflow");
  check_count(1);
  check_wait(second, false, true, true);
  require(rmw_destroy_wait_set(first) == RMW_RET_OK &&
          rmw_destroy_wait_set(second) == RMW_RET_OK &&
          rmw_event_fini(&silent) == RMW_RET_OK, "wait cleanup");
"""),
    ('  std::cout << "raw topic isolated;', """
  sub.reset();
  check_count(0);
  std::cout << "two wait sets, simultaneous data, coalescing, rearm and unread teardown passed\\n";
"""),
):
    assert text.count(marker) == 1
    text = text.replace(marker, before + marker)
text = text.replace('16 reported lost', '16 reported lost plus one unread')
arm = 'index' if '--index' in sys.argv else 'pending'
binary = 'check-index' if arm == 'index' else 'check'
source = out / (binary + '.cpp')
source.write_text(f'#include <future>\n#include "{arm}/standalone.hpp"\n' + text)
link = shlex.split((build / target / 'link.txt').read_text())
obj = source.with_suffix('.o')
subprocess.run([link[0], *args, '-c', source, '-o', obj], cwd=build, check=True)
link[link.index(str(target / 'qos_contract_check.cpp.o'))] = str(obj)
link = [arg.replace(f'={target}/link.d', f'={out}/check.d') for arg in link]
link[link.index('-o') + 1] = str(out / binary)
subprocess.run(link, cwd=build, check=True)
