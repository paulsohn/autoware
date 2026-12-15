set -eu
r=build/early/generic/review-990eb5c
test ! -e "$r/rmw_agnocast"
result=0
bash "$r/setup.sh" >"$r/setup.log" 2>&1 || result=$?
test "$result" -eq 4
grep -q 'limited=1 ret=1 .*wait eventfd failed' "$r/setup.log"
python3 "$r/fix.py"
for stage in regression broader universe repeat coarse; do
  bash "$r/$stage.sh" >"$r/$stage.log" 2>&1
done
cd "$r"
python3 paths.py
python3 crop.py
python3 graphs.py
python3 verify.py
