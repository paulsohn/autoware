set -eu
x=experiments/rmw-agnocast/composed-dec
b=../autoware-buffer-clean
w=$b/build/early/generic/compose18
u=$b/build/early/generic/dec18
mkdir -p "$w/src"
chmod 775 "$w"
cp "$x"/{host.cpp,recorder.cpp,CMakeLists.txt} "$w/src"
cp "$x"/*.sh "$x"/*.py "$w/"
cp "$u"/{manifest,guard.py} "$w/"
sed 's|generic/dec18|generic/compose18|g' "$u/road-runtime.sh" > "$w/runtime.sh"
sed 's|generic/dec18/\$BENCH_TAG|generic/compose18/$BENCH_TAG|' "$u/env.sh" > "$w/env.sh"
# The old endpoint expects the retired PointCloud2 backend. Use the generic endpoint for every pilot crop.
sed -i '/^environment=(-e/i if [[ $BENCH_ARM == cpp && ( $BENCH_TAG == straight* || $BENCH_TAG == branch* ) ]]; then\n  mounts+=(-v "$ws/build/early/generic/full-990eb5c/pressure/build/universe_crop_benchmark/libuniverse_endpoint.so:/ws/build/ipc-stage/ros/install/universe_crop_benchmark/lib/libuniverse_endpoint.so:ro")\nfi' "$w/runtime.sh"
