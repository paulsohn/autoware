# Start in the prepared colcon checkout with a fresh directory containing these scripts.
set -eu
g=build/early/generic
h=$g/notify-990eb5c
s=$g/select-wait
test ! -e "$h/rmw_agnocast"
mkdir "$h/crop" "$h/traces"
chmod g+w "$h"
cp -r "$s/rmw_agnocast" "$h/"
python3 "$h/marks.py"
bash "$h/build.sh" probe
bash "$h/run.sh" probe:loan:10:1 probe:loan:50:1 probe:loan:50:2 probe:loan:10:2
cp -r "$s/rmw_agnocast" "$h/"
bash "$h/build.sh" base
python3 "$h/pipe.py"
bash "$h/build.sh" pipe
bash "$h/tests.sh" pipe > "$h/tests.log" 2>&1
test "$(grep -c 'Passed' "$h/tests.log")" -eq 25
bash "$h/pairs.sh"
python3 "$h/pipe-marks.py"
bash "$h/build.sh" probePipe
bash "$h/run.sh" probePipe:loan:10:1 probePipe:loan:50:1 probePipe:loan:50:2 probePipe:loan:10:2
bash "$h/repeat.sh"
cd "$h"
sha256sum *.so > libraries.sha256
python3 report.py
python3 split.py
python3 placement.py
python3 frame_check.py
python3 verify.py
