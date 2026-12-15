# Run in the prepared colcon fixture checkout after race-990eb5c.
set -eu
g=build/early/generic
h=$g/qualify-990eb5c
r=$g/race-990eb5c
test ! -e "$h/rmw_agnocast"
chmod g+w "$h"
mkdir "$h"/{sync,road,crop,traces}
cp -r "$r/rmw_agnocast" "$h/"
cp "$r"/{base.so,burst.py,retire.py} "$h/"
python3 "$h/lock.py"
bash "$h/build.sh" candidate
bash "$h/hold.sh" candidate
bash "$h/check.sh" candidate
bash "$h/long.sh"
bash "$h/broader.sh"
test "$(grep -c 'callback_on_executor=0' "$h/registration.log")" -eq 10
test "$(grep -c 'callback_on_executor=1' "$h/registration.log")" -eq 10
bash "$h/regression.sh"
cd "$h"
python3 stats.py
python3 graphs.py
