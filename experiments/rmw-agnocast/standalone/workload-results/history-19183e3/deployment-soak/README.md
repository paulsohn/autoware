# Deployment checks and repeated publisher teardown

## Driver choice

The released 2.4.1 module and the experimental module have the same
version string. On this branch, rmw_init asks the registered device for
AGNOCAST_HAS_DEFERRED_HISTORY_CMD. Only the matching experimental module
advertises deferred returns. It supports a pending count, reader and
owner exit, and retryable batch copies. The proposed native history PR
only covers unreferenced samples. It does not advertise this capability.

Legacy EINVAL or ENOTTY selects ordinary publisher removal and one warning
per loaded RMW library. There is no history worker on that path. EINTR
retries the query. Any other error fails initialization. The experiment
does not replace the host module or turn a stock installation into one
with reclamation. See the [deployment policy](../../../../TUTORIAL.md).

## Reproduce

Use the [qualification fixture](../qualification/README.md), the Lyrical
Release overlay, patched rcl and heap hook from the [cleanup review](../cleanup-review/README.md).
Refresh the agnocastlib, agnocast_buffer and rmw_agnocast source copies,
run the parent build wrapper and run fullruntime contractdeps. Compare each
testobj/rmw_agnocast/test/*_check binary to its copy under bundle/lib.
The deps-only wrapper leaves existing contract binaries in place. Verify the bundled
libagnocast.so and librmw_agnocast.so match testinstall. Keep the earlier
worker-start and return-errors guest binaries and the patched /overlay/librcl.so.
Build in sequence under experiments/buffer/run-limited.sh.

Build modules with make -j1 against guest kernel 7.0.0-44. Use separate
directories under /tmp/rmw-life. Use stock-module from standalone 63b5ad9
and deploy-module from this revision. Use copies of the parent vm script
named stockvm and deploy-vm, changing the module copy source accordingly.
For long-vm use deploy-vm with a 400-second QEMU timeout. All tests use
fresh two-vCPU guests with 864 MiB and a 480 MiB shared memory filesystem.

From this directory run `bash prepare "$x"`, where x is the absolute
life-19183e3 scratch directory. Substitute soak.sh for probe.sh in the
colcon probe wrapper. From soakinstall/loan_reliability/bin copy check to
guest/overlay/soak and query and traffic into guest/overlay unchanged.
Set p to this directory's absolute path. Run from the experiment root.

    bash "$p/paired" stockvm:late
    bash "$p/paired" stockvm:stock
    bash "$p/paired" stockvm:early deploy-vm:patched long-vm:long
    bash "$p/paired" deploy-vm:patched-late deploy-vm:patched-early
    python3 "$p/summarize.py" /tmp/rmw-life
    bash "$p/paired" stockvm:query deploy-vm:query
    bash "$p/paired" stockvm:crash deploy-vm:crash
    bash "$p/paired" deploy-vm:../worker-start/check deploy-vm:../worker-start/stress
    bash "$p/paired" deploy-vm:recheck deploy-vm:../qualification/all

The first two commands deliberately reproduce capacity failures and exit
nonzero. Check the failed cycle and error before continuing. Run fullruntime
host-check on the stock host separately, redirecting combined output to
/tmp/rmw-life/deployment-host.log. Run `python3 "$p/results.py" /tmp/rmw-life`
to check individual statuses. The query binary deliberately injects EIO,
EINTR, ENOTTY and EINVAL before exercising an unmodified request.

## What is measured

Each cycle creates a fresh context and node. Four concurrent lanes share
that node. Each creates 32 publisher/subscriber pairs on its own topic,
publishes and takes a 4 KiB Image, then closes both endpoints. Each lane's
last message is 1 MiB every tenth cycle. Late means the shared view survives
publisher and subscription destruction. Mixed means every second view is
late. In both cases the final view from each lane also survives context
shutdown and is checked before release. Early releases every view first.

The pool snapshot counts live allocator blocks and bytes, and separately
counts backed file pages, including pages inside reusable free blocks.
The first sample follows a 100 ms quiet period. A nonzero patched sample
also gets a 500 ms grace check. The summary requires zero at the first
sample. RSS and process thread count are sampled every ten cycles.
The quick worker check is a separate process, hence a second legacy warning.

Crash traffic starts fresh processes for each pair. It kills one peer
while a one-MiB image is held and checks replacement delivery. The traffic
fixture preserves the original payload checks but logs post-crash and
shutdown retention separately so a leak cannot hide delivery results.

## Observations

All measurements below are from the isolated guests. Each process used
the same packaged hook and Release userspace. Stock sources matched
standalone commit 63b5ad9. Both drivers identified as 2.4.1.

- On stock, late returns exhausted the publisher table in cycle 33.
  Mixed returns exhausted it in cycle 65. Each lane retained 32 or 16
  records per cycle respectively, reaching 1,024 on that topic. The
  observed error was ENOBUFS, independent of total shared pool capacity.
- Early return avoided this registration failure over 100 cycles.
  Stock still retained 529 blocks per cycle, reaching 52,900 blocks
  and 99,478,400 bytes. The same count per cycle occurred with both
  other return orders until they stopped. This matches the 17 baseline
  blocks per context plus four blocks for each of 128 image publications.
- The patched mixed run recreated 1,000 contexts and 128,000 endpoint
  pairs in one process. Each quiet sample had zero live blocks. At the
  end, 4,284,416 bytes were backed, including 4,268,032 bytes in reusable
  free pages. All 100 thread samples read five. RSS grew during warmup,
  from 38,656 KiB at cycle 100 to 41,720 KiB at 200. It reached 42,776 KiB
  at 800 and 42,800 KiB at 1,000. This bounds observed growth over this
  run but does not prove constant process memory for indefinite operation.
- Both drivers delivered replacement traffic after ten reader and ten
  writer crashes. After reader death the surviving publisher had 3,552
  live bytes on the patched driver versus 1,052,512 on stock. After
  shutdown all 40 normally exiting peers on the patched driver reached
  zero live blocks. Stock retained 17 to 25 per peer until process exit.
- All three patched 100-cycle return orders completed with no live pool
  blocks at any checkpoint. A separate quick publisher process attempted
  one worker start with each patched module run and zero on stock.
- The first guest contract run timed out in all four failure-injection
  scenarios. The bundled reader_failure_check still used the previous
  private Context layout when taking the reader mutex. Its hash differed
  from the rebuilt binary. The other nine executables matched. Refreshing
  the test bundle fixed all four focused cases without changing the RMW,
  module, fixture logic or timeouts. The paired launcher now compares
  guest test binaries against the colcon outputs before contract runs.
