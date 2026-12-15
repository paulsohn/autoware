# Run after the initial replay in a quiet window. Keep round 1 for correctness only.
set -eu
h=build/early/generic/qualify-990eb5c
cp "$h/candidate.so" "$h/probecandidate.so"
bash "$h/run.sh" probecandidate:loan:10:1 probecandidate:loan:50:1
bash "$h/universe.sh" road:coarse:base:2 road:coarse:native:2 road:coarse:candidate:2 \
  road:fine:candidate:2 road:fine:native:2 road:fine:base:2 \
  road:fine:base:3 road:fine:native:3 road:fine:candidate:3 \
  road:coarse:candidate:3 road:coarse:native:3 road:coarse:base:3
for grid in coarse fine;do
 for arm in cpp-base cpp-candidate native-native;do
  for trial in 2 3;do test -f "$h/road/${arm%-*}-$grid-${arm#*-}$trial.ok";done
 done
done
cd "$h"
python3 graphs.py
python3 winners.py
