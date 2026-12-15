# Use a fresh overlay in the prepared colcon fixture checkout.
set -eu
g=build/early/generic
h=$g/race-990eb5c
w=experiments/rmw-agnocast/standalone/workload-results
test ! -e "$h/rmw_agnocast"
chmod g+w "$h"
mkdir "$h/crop" "$h/traces"
cp -r "$g/select-wait/rmw_agnocast" "$h/"
cp "$w"/direct-990eb5c/{burst,retire}.py "$h/"
cp "$w/handoff-990eb5c/dual.patch" "$h/"
bash "$h/build.sh" base
(cd "$h/rmw_agnocast"; patch -p1 <../dual.patch)
bash "$h/build.sh" dual
python3 "$h/race.py"
bash "$h/build.sh" race
bash "$h/tests.sh" race > "$h/tests.txt" 2>&1
test "$(grep -c 'Passed' "$h/tests.txt")" -eq 25
bash "$h/check.sh" race base > "$h/check.txt" 2>&1
for a in base dual race; do cp "$h/$a.so" "$h/probe$a.so"; done
bash "$h/run.sh" probebase:loan:10:1 probedual:loan:10:1 proberace:loan:10:1 \
  proberace:loan:50:1 probedual:loan:50:1 probebase:loan:50:1
bash "$h/pairs.sh"
cp "$h/hold.cpp" "$h/rmw_agnocast/"
cat "$h/hold.cmake" >> "$h/rmw_agnocast/CMakeLists.txt"
bash "$h/build.sh" checked
status=0
bash "$h/hold.sh" base race > "$h/hold.txt" 2>&1 || status=$?
test "$status" -ne 0
grep -q "guard while notification is held: blocked" "$h/hold.txt"
bash "$h/guard.sh"
bash "$h/control.sh" > "$h/control.txt" 2>&1
cd "$h"
python3 winners.py
python3 report.py
python3 verify.py
sha256sum base.so dual.so race.so guarded.so > libraries.sha256
