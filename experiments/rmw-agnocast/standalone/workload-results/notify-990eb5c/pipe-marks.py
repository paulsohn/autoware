"""Instrument the pipe arm at the same boundaries as the CV probe."""
from pathlib import Path
root = Path(__file__).parent/'rmw_agnocast/src'
header = root/'rmw_agnocast.hpp'
s = header.read_text().replace('#pragma once', '''#pragma once
extern "C" void stage_mark(const char *, long) __attribute__((weak));''')
s = s.replace('std::lock_guard lock(signals_mutex);', '''stage_mark("notify",0);
    std::lock_guard lock(signals_mutex);
    stage_mark("locked",0);''')
s = s.replace('while (write(waiter', 'stage_mark("signal",0); while (write(waiter')
s = s.replace('errno == EINTR) {}', 'errno == EINTR) {} stage_mark("signaled",0);')
header.write_text(s)
p = root/'context.cpp'
s = p.read_text().replace('while (!(awake = active())) {', '''while (true) {
          stage_mark("resume",0);
          awake = active();
          stage_mark("scanned",awake);
          if (awake) break;''')
s = s.replace('if ((result < 0', 'stage_mark("polled",0); if ((result < 0')
s = s.replace('return awake ?', 'stage_mark("filtered",0); return awake ?')
p.write_text(s)
