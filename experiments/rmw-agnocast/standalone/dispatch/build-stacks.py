"""Recompile only the traced objects from the Release colcon builds in /ws."""
from pathlib import Path
import shlex
import subprocess
import sys
import shutil

root = Path('/ws')
out = root / 'build/dispatch/stacks'
if '--detail' in sys.argv:
    out = out / 'detail'
out.mkdir(parents=True, exist_ok=True)
if '--self' not in sys.argv and '--pending' not in sys.argv and '--receiver' not in sys.argv:
    subprocess.run(['gcc', '-O3', '-shared', '-fPIC', '-Wall', '-Wextra',
                    Path(__file__).with_name('stack-hooks.c'), '-o', out / 'hooks.so', '-ldl'], check=True)


def instrument(build, target, sources, changes):
    build = root / 'build' / build
    cmake = Path(f'CMakeFiles/{target}.dir')
    flags = dict(line.split(' = ', 1) for line in (build / cmake / 'flags.make').read_text().splitlines()
                 if ' = ' in line)
    args = shlex.split(' '.join(flags[k] for k in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')))
    assert '-O3' in args and '-DNDEBUG' in args
    link = shlex.split((build / cmake / 'link.txt').read_text())
    if '--pending' in sys.argv:
        # Context layout differs. Reuse only objects from this exact arm.
        for i, arg in enumerate(link):
            if arg.endswith('.cpp.o') and Path(arg).with_suffix('').name not in changes:
                link[i] = str(root / sources / Path(arg).name)
    for name, edits in changes.items():
        source = root / sources / name
        text = source.read_text()
        for marker, replacement in edits:
            assert text.count(marker) == 1, marker
            text = text.replace(marker, replacement)
        private = out / source.name
        private.write_text('#include <stdint.h>\nextern "C" void path_mark(const char *, int64_t, uintptr_t);\n' + text)
        obj = private.with_suffix('.o')
        subprocess.run([link[0], *args, '-iquote', source.parent, '-c', private, '-o', obj],
                       cwd=build, check=True)
        link[link.index(str(cmake / (name + '.o')))] = str(obj)
    link = [arg.replace(f'={cmake}/link.d', f'={out}/{target}.d') for arg in link]
    link[link.index('-o') + 1] = str(out / f'lib{target}.so')
    subprocess.run(link, cwd=build, check=True)


if '--receiver' in sys.argv:
    out = root / 'build/dispatch/universe/tagged'
    out.mkdir(exist_ok=True)
    instrument('tutorial-clean-03baee9/build/agnocastlib', 'agnocast',
               'src/core/agnocast/src/agnocastlib', {
        'src/agnocast_callback_info.cpp': [
            ('#define RECEIVE_MARK(stage) ((void)0)', '#define RECEIVE_MARK(stage) path_mark(stage, 0, 0)'),
            ('RECEIVE_MARK("invoke");', '''const auto & topic = callback_info.topic_name;
    const bool cloud = topic == "/output" || topic.find("/output/") != std::string::npos;
    path_mark(cloud ? "cloud" : "other", entry_id, entry_addr);''')],
    })
    sys.exit(0)
if '--self' not in sys.argv and '--pending' not in sys.argv:
    instrument('tutorial-clean-03baee9/build/agnocastlib', 'agnocast',
               'src/core/agnocast/src/agnocastlib', {
        'src/agnocast_callback_info.cpp': [
            ('#define RECEIVE_MARK(stage) ((void)0)', '#define RECEIVE_MARK(stage) path_mark(stage, 0, 0)'),
            ('RECEIVE_MARK("invoke");', 'path_mark("invoke", entry_id, entry_addr);')],
        'src/agnocast_publisher.cpp': [
            ('if (ioctl(agnocast_fd, AGNOCAST_PUBLISH_MSG_CMD',
             'path_mark("publish_in", 0, msg_virtual_address);\n  if (ioctl(agnocast_fd, AGNOCAST_PUBLISH_MSG_CMD'),
            ('TRACEPOINT(agnocast_publish, publisher_handle,',
             'path_mark("publish_out", publish_msg_args.ret_entry_id, msg_virtual_address);\n  TRACEPOINT(agnocast_publish, publisher_handle,')],
    })
changes = {
    'endpoints.cpp': [
        ('pending.push_back({std::move(sample), header, system_ns(), ++sequence});',
         'pending.push_back({std::move(sample), header, system_ns(), ++sequence});\n'
         '              path_mark("queued", 0, 0);')],
}
if '--detail' in sys.argv:
    changes['endpoints.cpp'].extend([
        ('for (int fd : context->signals) {',
         'path_mark("signal", 0, 0);\n            for (int fd : context->signals) {'),
        ('} else {\n            context->notify();',
         '  path_mark("signalled", 0, 0);\n          } else {\n            context->notify();'),
        ('++unreported;\n        },', '++unreported;\n          path_mark("admitted", 0, 0);\n        },'),
    ])
    changes['context.cpp'] = [
        ('lock.lock();\n        awake = active();',
         'path_mark("routes", 0, 0);\n        lock.lock();\n        awake = active();'),
        ('if (awake || (timeout && Clock::now() >= end))',
         'path_mark("active", 0, 0);\n        if (awake || (timeout && Clock::now() >= end))'),
        ('return awake ? RMW_RET_OK : RMW_RET_TIMEOUT;',
         'path_mark("filtered", 0, 0);\n  return awake ? RMW_RET_OK : RMW_RET_TIMEOUT;'),
    ]
source = 'src/rmw_agnocast'
if '--pending' in sys.argv:
    assert '--detail' in sys.argv
    arm = sys.argv[sys.argv.index('--pending') + 1]
    assert arm in ('baseline', 'pending', 'index')
    source = f'build/dispatch/pending/{arm}'
    out = root / (source + '-timed')
    out.mkdir()
    for name in ('hooks.so', 'libagnocast.so'):
        shutil.copyfile(root / 'build/dispatch/stacks/return' / name, out / name)
    event_test = '    if (events)' if arm == 'baseline' else '    if (events && s->pending_events.load(std::memory_order_relaxed))'
    if arm == 'index':
        event_test = '    if (indexed && events) {'
    else:
        event_test += '\n      for'
    changes['context.cpp'].extend([
        (event_test, '    path_mark("scan", 0, 0);\n' + event_test),
        ('    if (services)\n      for', '    path_mark("scanned", 0, 0);\n    if (services)\n      for'),
    ])
if '--self' in sys.argv:
    assert '--detail' in sys.argv
    source = 'build/dispatch/self/skip'
    detail = out
    out = detail.parent / 'skip'
    out.mkdir(exist_ok=True)
    for name in ('hooks.so', 'libagnocast.so'):
        shutil.copyfile(detail / name, out / name)
instrument('float-copy-adoption/experiment/build/rmw_agnocast', 'rmw_agnocast', source, changes)
