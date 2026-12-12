"""Toggle the scan policy in one RMW image using the previous pending-counter build."""
from pathlib import Path
import shlex
import shutil
import subprocess

here = Path(__file__).resolve().parent
root = Path('/ws/build')
base = root / 'dispatch/pending'
build = root / 'float-copy-adoption/experiment/build/rmw_agnocast'
target = Path('CMakeFiles/rmw_agnocast.dir')
flags = dict(line.split(' = ', 1) for line in (build / target / 'flags.make').read_text().splitlines()
             if ' = ' in line)
args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
assert '-O3' in args and '-DNDEBUG' in args
for variant in ('plain', 'timed'):
    timed = variant == 'timed'
    out = root / 'dispatch/switch' / variant
    out.mkdir(parents=True)
    src = base / ('pending-timed' if timed else 'pending')
    text = (src / 'context.cpp').read_text()
    header = '#include <algorithm>\n#include <cstdio>\n#include <cstdlib>\n'
    marker = '  auto active = [&] {'
    assert text.count(marker) == 1
    text = text.replace(marker, (here / 'switch.inc').read_text() + """
  static thread_local ScanSchedule schedule;
  const bool fast = schedule.fast();
""" + marker)
    load = 's->pending_events.load(std::memory_order_relaxed)'
    assert text.count(load) == 2
    text = text.replace(load, f'(!fast || {load})')
    marker = '  return awake ? RMW_RET_OK : RMW_RET_TIMEOUT;'
    assert text.count(marker) == 1
    text = text.replace(marker, """
  if (awake && !starts.empty() &&
      std::any_of(subs->subscribers, subs->subscribers + subs->subscriber_count,
                  [](void * p) { return p != nullptr; })) {
    schedule.record(s->pending_events.load(std::memory_order_relaxed) != 0);
  }
""" + marker)
    source = out / 'context.cpp'
    source.write_text(header + text)
    if timed:
        for name in ('libagnocast.so', 'hooks.so'):
            shutil.copyfile(src / name, out / name)
    link = shlex.split((build / target / 'link.txt').read_text())
    obj = out / 'context.cpp.o'
    subprocess.run([link[0], *args, '-iquote', base / 'pending', '-c', source, '-o', obj],
                   cwd=build, check=True)
    for i, arg in enumerate(link):
        if arg.endswith('.cpp.o'):
            name = Path(arg).name
            file = base / 'pending' / name
            if name == obj.name:
                file = obj
            elif timed and name == 'endpoints.cpp.o':
                file = src / 'endpoints.o'
            link[i] = str(file)
    link = [arg.replace(f'={target}/link.d', f'={out}/link.d') for arg in link]
    link[link.index('-o') + 1] = str(out / 'librmw_agnocast.so')
    subprocess.run(link, cwd=build, check=True)
