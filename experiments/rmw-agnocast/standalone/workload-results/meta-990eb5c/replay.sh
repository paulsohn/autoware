# Run from a prepared colcon fixture checkout using fresh scratch outputs.
set -eu
g=build/early/generic
h=$g/meta-990eb5c
s=$g/select-wait
test ! -e "$h/rmw_agnocast"
mkdir "$h/crop" "$h/traces"
chmod g+w "$h"
cp -r "$s/rmw_agnocast" "$h/"
bash "$h/build.sh" base
python3 "$h/instrument.py"
bash "$h/build.sh" probe
bash "$h/run.sh" probe:loan:10:1 probe:view:10:1 probe:view:50:1 probe:loan:50:1 \
  probe:loan:50:2 probe:view:50:2 probe:view:10:2 probe:loan:10:2
python3 "$h/candidate.py" probe
bash "$h/build.sh" probeCap
cp "$s"/rmw_agnocast/src/{reader,context,endpoints,rmw}.cpp "$h/rmw_agnocast/src/"
python3 "$h/candidate.py"
bash "$h/build.sh" cap
bash "$h/run.sh" probeCap:loan:10:1 probeCap:loan:50:1 probeCap:loan:50:2 probeCap:loan:10:2

pairs() {
  local first=$1 second=$2 start=$3 r hz arm order
  local jobs=()
  for ((r=start; r<start+4; ++r)); do
    order=("$first" "$second")
    if ((r==start+1 || r==start+2)); then order=("$second" "$first"); fi
    for hz in 10 50; do
      for arm in "${order[@]}"; do jobs+=("$arm:loan:$hz:$r"); done
    done
  done
  bash "$h/run.sh" "${jobs[@]}"
}
pairs base cap 1
python3 "$h/meta-more.py"
bash "$h/build.sh" meta
bash "$h/meta-check.sh" cap meta
pairs meta cap 5
cp "$s/rmw_agnocast/src/rmw.cpp" "$h/rmw_agnocast/src/"
python3 "$h/meta-more.py"
bash "$h/build.sh" only
bash "$h/meta-check.sh" only
pairs base only 9
cd "$h"
sha256sum *.so > libraries.sha256
python3 analyze.py
python3 meta-report.py
python3 meta-matched.py
