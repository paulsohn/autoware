set -eu
g=build/early/generic
h=$g/qualify-990eb5c
r=$g/review-990eb5c
mkdir -p -m 775 "$r/crop" "$r/sync" "$r/road"
sed 's/qualify-990eb5c/review-990eb5c/g' "$h/universe.sh" > "$r/graphs.sh"
sed 's/qualify-990eb5c/review-990eb5c/g' "$h/run.sh" > "$r/crop.sh"
bash "$r/crop.sh" base:cpu:50:1 fixed:cpu:50:1 fixed:view:50:1 base:view:50:1 \
 base:loan:50:1 fixed:loan:50:1 fixed:loan:10:1 base:loan:10:1
bash "$r/graphs.sh" sync:nominal:fixed:1 sync:double:fixed:1 sync:jitter:fixed:1 \
 sync:saturation:base:1 sync:saturation:fixed:1 sync:overflow:fixed:1 \
 road:coarse:fixed:1 road:fine:fixed:1
test "$(find "$r/sync" -name '*.ok' |wc -l)" -eq 6
test "$(find "$r/road" -name '*.ok' |wc -l)" -eq 2
