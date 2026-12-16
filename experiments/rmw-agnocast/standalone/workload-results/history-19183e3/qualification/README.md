# Publisher history qualification

Tested through f243ecfb5 with the standalone 63b5ad9 Lyrical rcl overlay.
The stock host remained on 2.4.1. Only isolated guests loaded other modules.
Follow the parent README with deferred/probe replacing probe. Use the
cache-diagnosis/rcl-overlay recipe for the patched library and cache probe.
Place librcl.so, check and libinterleave.so from that build in
/tmp/rmw-life/guest/overlay. The historical scripts assume this path.

Copy contracts, recovery, host-check, stock-probe, contractdeps, bound.sh
and boundary from here to build/early/generic/life-19183e3 in the build
checkout. Use the parent cache-diagnosis/fullruntime wrapper for host-check,
stock-probe and contractdeps in that order. Use the parent build wrapper
with bound.sh instead of build.sh and copy boundinstall/loan_reliability/bin/check
to guest/overlay/boundary. From the experiment root run the python and
add-deps scripts here with bash. The initial guest lacked em and the
visualization message codecs, causing three test failures. Adding those
dependencies fixed all three without changing the implementation.

Run each of run, crash, limit, all and paired with the parent vm wrapper,
using absolute paths and experiments/buffer/run-limited.sh. For the stock
control export 63b5ad9:agnocast_kmod from standalone to /tmp/rmw-life/stock-module.
Compile from inside that directory with make -j1 (repeat if the first link
misses agnocast_main.o). In a copy of vm change only the module copy source
from kmod/agnocast.ko to stock-module/agnocast.ko and repeat paired.
Both drivers identify as 2.4.1. Inspect each scenario status before poweroff.

* host.txt and guest.txt passed 25/25 contracts each. Each recovered from
  50 pool pressure cycles and completed 50 shutdowns per executor with
  single-threaded, multi-threaded and event-based dispatch.
* run.txt passed eight lifetime modes at depths one and four with zero
  live blocks after shutdown. crash.txt passed 1,024 endpoint pairs on
  one node, four 1,030-registration sweeps, and three abrupt exits each
  for readers and writers with successful replacement traffic.
* stockvm-paired.txt and vm-paired.txt keep userspace identical. Ordered,
  forced, logging and serialized probes retained 17, 17, 19 and 18 blocks
  with stock, matching stock-probe.txt. Status 3 means nonzero live blocks
  after shutdown. All four reached zero with the experimental module.
* limit.txt records a separate availability limit. One persistent subscriber
  uses ID zero. Both early and late release then fail at publisher 4,096
  with ENOSPC. Closing the final subscriber and reopening the topic allows
  delivery through iteration 4,100. Status zero here includes that explicit
  recovery. There is no automatic recovery on a continuously occupied topic.
