from pathlib import Path
root=Path(__file__).parent/'rmw_agnocast/src'
def edit(name,*pairs):
    path=root/name
    source=path.read_text()
    for old,new in pairs:
        assert source.count(old)==1,old
        source=source.replace(old,new)
    path.write_text(source)
edit('rmw_agnocast.hpp',
    ('#pragma once','#pragma once\nextern "C" void stage_mark(const char *, long) __attribute__((weak));'),
    ('std::lock_guard lock(signals_mutex);','stage_mark("notify",0);\n    std::lock_guard lock(signals_mutex);\n    stage_mark("locked",0);'),
    ('waiter->changed.notify_one();','{ stage_mark("signal",0); waiter->changed.notify_one(); stage_mark("signaled",0); }'))
edit('context.cpp',
    ('ScopedWaiter registration(*s, subs, changed);','''ScopedWaiter registration(*s, subs, changed);
      bool initial = true;
      auto probe = [&] {
        if (initial) { initial = false; return active(); }
        stage_mark("resume",0);
        bool result = active();
        stage_mark("scanned",result);
        return result;
      };'''),
    ('std::chrono::nanoseconds(timeout->nsec), active);','std::chrono::nanoseconds(timeout->nsec), probe);'),
    ('changed.wait(lock, active);','changed.wait(lock, probe);'),
    ('return awake ?', 'stage_mark("filtered",0); return awake ?'))
