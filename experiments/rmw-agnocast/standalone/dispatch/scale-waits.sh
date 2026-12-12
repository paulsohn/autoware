#!/usr/bin/env bash
# Run inside the same bounded runtime as the selective graph benchmark.
set -eu
e=experiments/rmw-agnocast/standalone/dispatch
out=build/dispatch/pending/scale-results
if [[ ${1:-} == grouped ]]; then out=build/dispatch/pending/grouped-results; fi
expected=20
shape=regular
if [[ ${1:-} == unlocked ]]; then
  out=build/dispatch/pending/unlocked-results
  expected=26
  shape=varied
fi
mkdir "$out"
export BUFFER_RUNTIME_ONLY=1
for n in {1..6}; do
  arms=(baseline selective)
  if ((n % 2 == 0)); then arms=(selective baseline); fi
  if [[ ${1:-} == grouped ]]; then
    case $n in
      1) arms=(baseline selective grouped) ;;
      2) arms=(grouped selective baseline) ;;
      3) arms=(selective grouped baseline) ;;
      4) arms=(baseline grouped selective) ;;
      5) arms=(grouped baseline selective) ;;
      6) arms=(selective baseline grouped) ;;
    esac
  fi
  if [[ ${1:-} == unlocked ]]; then
    arms=(baseline unlocked)
    if ((n % 2 == 0)); then arms=(unlocked baseline); fi
  fi
  order=normal
  if ((n % 4 == 2 || n % 4 == 3)); then order=reverse; fi
  for arm in "${arms[@]}"; do
    log="$out/$arm-$n.log"
    bash "${DISPATCH_RUNNER:-experiments/buffer/run-lyrical.sh}" --stripped \
      bash "$e/check-pending.sh" "$arm" scale "$order" "$shape" > "$log" 2>&1 ||
      { tail -10 "$log"; exit 1; }
    [[ $(grep -c '^scale,' "$log") == "$expected" ]]
    echo "$arm $n $order"
  done
done
