# Option B — subscription negotiation

Use the fcd53663f RMW and the Stage 1 patched rclcpp without the option C
overlays. Reuse the same stock-header publisher from the COW experiment.
The receiver uses the standard subscription setting "any" except in the
default case. Only the adapter knows the fixture-specific view class.
The test compares the payload address with the publisher's loan, drops
the subscription, checks private-copy isolation and checks final release.

From the experiment worktree, prepare a disposable source directory.

```bash
here=experiments/rmw-agnocast/standalone
v=build/negotiation
mkdir -p "$v"
cp "$here/negotiation/probe.cmake" "$v/CMakeLists.txt"
cp "$here/negotiation/reader.cpp" "$here/negotiation/run.sh" "$v/"
cp "$here/road/host_cloud_view.hpp" "$v/"
cp "$here/cow/probe.cpp" "$v/writer.cpp"
```

In the guarded Lyrical shell, use the same path, source the Release
rclcpp overlay and use the Stage 1 compiler flags. After building,
source the A2 agnocastlib and base RMW overlays. Export AGNOCAST_HOOK
as the absolute path to the matching heaphook. The runner preloads
the child processes only.

```bash
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
cmake -S "$v" -B "$v/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$v/build" -j1
unset LD_PRELOAD
unset AGNOCAST_RMW_HOST_VIEW
bash "$v/run.sh"
export AGNOCAST_RMW_HOST_VIEW=1
bash "$v/run.sh"
```

| Consumer | View disabled | View enabled |
| --- | --- | --- |
| Default ConstSharedPtr | CPU | CPU |
| any, ConstSharedPtr | CPU | Shared |
| any, UniquePtr | CPU | CPU |
| any, manual take on a const callback subscription | CPU | Shared |
| any, mutable SharedPtr | CPU | Shared |

In this executor path, UniquePtr dispatch copy-constructs a message and
the fixture's clone() creates CPU storage. SharedPtr dispatch passes
the existing message. Manual take bypasses callback dispatch. A shared
view rejects ordinary data() with the original headers. Mutable ownership
of a message does not imply writable bytes. The adapter must inspect
the backend and materialize a CPU copy for editing. Only use "any"
if the adapter can handle every backend that may arrive. Otherwise
request known compatible backends explicitly.
