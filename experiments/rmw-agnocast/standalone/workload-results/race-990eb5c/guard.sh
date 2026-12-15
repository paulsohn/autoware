set -eu
h=build/early/generic/race-990eb5c
python3 "$h/guarded.py"
bash "$h/build.sh" guarded > "$h/guarded.txt" 2>&1 || { tail -20 "$h/guarded.txt"; exit 1; }
bash "$h/hold.sh" guarded > "$h/hold-guarded.txt" 2>&1 || { tail -15 "$h/hold-guarded.txt"; exit 1; }
cat "$h/hold-guarded.txt"
bash "$h/check.sh" guarded > "$h/check-guarded.txt" 2>&1 || { tail -15 "$h/check-guarded.txt"; exit 1; }
grep '^worker' "$h/check-guarded.txt"
bash "$h/tests.sh" guarded > "$h/tests-guarded.txt" 2>&1 || { tail -15 "$h/tests-guarded.txt"; exit 1; }
test "$(grep -c 'Passed' "$h/tests-guarded.txt")" -eq 25
cp "$h/guarded.so" "$h/probeguarded.so"
bash "$h/run.sh" probeguarded:loan:10:1 probeguarded:loan:50:1
jobs=()
for r in 5 6 7 8; do
  order="guarded base"
  if [[ $r == 6 || $r == 7 ]]; then order="base guarded"; fi
  for hz in 50 10; do
    for arm in $order; do jobs+=("$arm:loan:$hz:$r"); done
  done
done
bash "$h/run.sh" "${jobs[@]}"
