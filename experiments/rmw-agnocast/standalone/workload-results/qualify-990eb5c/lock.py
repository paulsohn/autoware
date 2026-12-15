from pathlib import Path
p = Path(__file__).parent / 'rmw_agnocast/src/transport.cpp'
s = p.read_text()
old = '''  if (opportunistic) {
    if (!lock.try_lock() || reader_.worker_only) return false;'''
new = '''  // A new registration must not install a callback between checking
  // eligibility and admission. Never wait for it on an executor thread.
  std::unique_lock registration(reader_.callback_mutex, std::defer_lock);
  if (opportunistic) {
    if (!lock.try_lock() || !registration.try_lock() || reader_.worker_only) return false;'''
assert s.count(old)==1
p.write_text(s.replace(old,new))
