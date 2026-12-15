set -eu
d=build/early/generic/road-wake-990eb5c
cp build/early/generic/qualify-990eb5c/candidate.so "$d/full.so"
bash "$d/run.sh" base:base1:off full:full1:off solo:limited1:off solo:limited2:off full:full2:off base:base2:off
bash "$d/crop.sh" base:loan:10:1 solo:loan:10:1 solo:loan:50:1 base:loan:50:1 \
  base:loan:50:2 solo:loan:50:2 solo:loan:10:2 base:loan:10:2
