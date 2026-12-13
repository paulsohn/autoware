# Borrowed CPU access experiment

This is a disposable Lyrical overlay. The transport fixture comes from
fcd53663f so the reader gets a real retained IPC loan without changing
the generic CDR branch. Only the test fixture knows about PointCloud2.
The header patch borrows a CPU vector with a shared lifetime owner.
It does not implement generic extraction of Buffer fields from messages.

The probe compares a stock reader, a reader built with only the Buffer
patch, and a reader also built with an experimental rclcpp default.
The publisher always uses the original headers and the fixture RMW.
The address is measured after publication storage is constructed.
This checks subscriber-side sharing, not publisher-side zero copy.

## Reproduce

Use the Stage 1 Lyrical setup, patched production rclcpp, A2 agnocastlib,
matching device and hook. Start in the experiment repository with git
and patch available. Set BUFFER_INCLUDE and RCLCPP_INCLUDE to the two
include roots containing rosidl_buffer/buffer.hpp and
rclcpp/subscription_options.hpp. Use a fresh path mounted in the build
container. The script copies the fixture and overlays only two headers.

```bash
export v=build/cow
bash experiments/rmw-agnocast/standalone/cow/prepare.sh "$v"
```

In the Lyrical build shell, use the same relative path for v. Source
the ROS, rclcpp and agnocastlib overlays first. Select an installed RMW
for CMake discovery. The runtime uses the experimental RMW.

```bash
export v=build/cow
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export CMAKE_BUILD_PARALLEL_LEVEL=1
colcon --log-base "$v/log" build --paths "$v/rmw_agnocast" --executor sequential --build-base "$v/obj" --install-base "$v/install" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
cmake -S "$v" -B "$v/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$v/build" -j1
cp "$v/build/"{stock,explicit,patched} "$v/"
source "$v/install/local_setup.bash"
unset LD_PRELOAD
bash "$v/run.sh" stock:copy explicit:copy explicit:explicit patched:serialize
```

Export AGNOCAST_HOOK before running the last command. Use the absolute
path to the released hook. The runner preloads it in each child only.
Expect shared=0, 0, 1, 1. The reader drops the subscription while
retaining the message. It checks const access, forwarding to an owned
CPU subscriber, private edits, iterator positions and vector conversion.
The two sharing cases also serialize and deserialize the received cloud.

For the standalone lifetime check, use GCC 15 without the preload.

```bash
g++-15 -std=c++20 -O3 -fsanitize=address,undefined -I"$v/include" -I/opt/ros/lyrical/include/rosidl_buffer "$v/alias.cpp" -o "$v/alias"
"$v/alias"
```

## Why this cannot be a transparent default

The alias test intentionally detects expiry using a weak owner. Reading a
const pointer and then asking for a writable pointer can release the first
allocation before any write occurs. A caller retaining the old pointer
would have a dangling pointer. Holding the old allocation longer would
still leave a stale view. Non-const reads can also trigger a full copy.
The swap overloads can now allocate and lose their noexcept guarantee.
The header overlays change inline definitions across translation units.
A successful mixed-header probe does not establish ABI or ODR safety.

Keep owned CPU delivery as the default. A safer design lends immutable
data only to consumers that accept that contract. Materialize an owned
vector when making a mutable message copy. A new backend must also pin
the IPC registration and loan until the last borrowed view is released.

## Parked option C — opt-in borrow contract

A caller can deliberately adopt stricter borrowing rules. Read through
a const Buffer. End every pointer, iterator, reference and span borrow
from that object before calling a mutable accessor, including non-const
data() or begin(). Reacquire views after the edit. An independently
owned Buffer copy can keep its own read borrow while another copy edits.
C++ does not enforce these rules. A lock alone cannot extend a released
allocation's lifetime.

The GCC 15 ASan/UBSan probe passed 10,000 scoped read/edit cycles with
one and two owners. This tests compliant callers. Keep the prototype
isolated here. The automatic rclcpp default in rclcpp.patch is a test
arm only. It must not silently impose this contract on existing callers.
