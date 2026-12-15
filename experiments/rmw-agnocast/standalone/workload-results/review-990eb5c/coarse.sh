set -eu
r=build/early/generic/review-990eb5c
bash "$r/graphs.sh" road:coarse:base:2 road:coarse:fixed:2 road:coarse:fixed:3 road:coarse:base:3
test "$(find "$r/road" -name '*.ok' |wc -l)" -eq 6
