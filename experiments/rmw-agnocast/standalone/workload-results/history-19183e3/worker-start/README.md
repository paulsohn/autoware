# Reserve cleanup capacity before publication

When the last publisher closes with an outstanding loan, there may be no
future RMW call to start a worker. In bca104a00 both creation attempts
failed under forced EAGAIN. The payload stayed readable, but one second
after release its finalizer had still not run and its plugin was loaded.
Allowing thread creation again before releasing the view made no difference.

The first Writer now starts a single sleeping thread. Failed initialization
propagates through publisher creation and the next creation can retry.
The worker does no work on normal publication. Only a writer needing
deferred cleanup pins the RMW for the rest of the process. Ordinary direct
unload still joins the idle worker and releases the RMW.

## Repeat

Use the [cleanup](../cleanup-review/README.md) and
[interrupted-return](../return-errors/README.md) fixtures in the existing
Lyrical Release workspace. From here run `bash prepare "$x"` with the
absolute life-19183e3 scratch directory. Build it through cleanup-build
and copy cleanupinstall/loan_reliability/bin/startup to /overlay/startup.
Keep /overlay/fault from the interrupted-return checks and the existing
libfinalizer.so. Use the bca104a00 guest kernel throughout.

Run the same check script with the bca104a00 and candidate RMW libraries,
then stress with the candidate. From the experiment root, set p to this
directory's absolute path and use the copy-vm launcher from the return-copy
experiment. Compare the installed and bundled RMW library before each run.

    bash experiments/buffer/run-limited.sh bash /tmp/rmw-life/copy-vm "$p/check"
    bash experiments/buffer/run-limited.sh bash /tmp/rmw-life/copy-vm "$p/stress"

Inspect child results, not just guest exit. The startup executable uses
the direct loader and intercepts pthread_create in that process only.
It simulates resource exhaustion without exhausting the machine.

- Ordinary release allows unloading. Pending release keeps the RMW loaded.
- Persistent denies new threads from close onward. Recover allows them
  again before the reader releases its view. Both now finalize exactly once
  after node, context and caller library handle destruction.
- Create denies worker startup during publisher creation. The old library
  succeeds without reserving a thread (fixture status 21). The candidate
  reports the error and a retry succeeds.
- Exhaust rejects 1,025 consecutive creations on a topic with a live
  subscription before a successful retry. Many creates and closes another
  256 publishers without another worker. Quick closes an empty publisher
  and unloads the RMW immediately in 50 fresh processes.
- Initial and worker repeat the two interrupted ioctl checks. The old
  return-errors thread counts specifically describe lazy startup.

For regression.txt use the cleanup-review pin-check, direct-check,
unload-check and exit-check scripts, driver-review/owners, qualification
crash, run and all with the candidate guest. Use fullruntime host-check
for the stock 2.4.1 host. Only the guest exercises deferred kernel returns.

## Deployment cost and limits

In three runs the worker stack reserved 8 MiB, with 16 KiB resident
according to mincore. Its CPU clock did not advance over a one-second idle
interval after 100 ms settling. These figures exclude other thread costs,
active stack growth and memory locking. One thread per loaded RMW instance
is required even on a legacy driver. Budget for it before constraining
thread count or address space. No latency benchmark was run.

This resolves thread startup failure for accepted writers. It does not
guarantee progress for a reader that never releases a loan, a failed loader
pin or a permanent kernel return error. Stock 2.4.1 still lacks history
returns and cannot provide the guest's reclamation guarantee.
