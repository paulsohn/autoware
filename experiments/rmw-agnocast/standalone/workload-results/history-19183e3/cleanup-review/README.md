# Deferred publisher cleanup and library lifetime

## What failed

With 34fe66e52 userspace, executable-linked finalizers never ran after
a reader kept a sample past writer destruction. The loader cannot reopen
the main executable by path. Rejecting C++ allocations on the closing
thread also prevented the queue from accepting work. In before.txt the
fixture aborted two cases when it detected that the plugin was already
gone. The other pressure case observed zero finalizations.

Reserve a queue entry and identify the finalizer during publisher creation.
The glibc link map distinguishes the executable from a shared object.
Hold the latter open until destruction finishes. Splicing the reserved
entry into the queue and using pthread_create for the lazy worker avoids
C++ allocation on the closing thread. This adds work to publisher creation,
including one queue node per writer. No per-sample change was intended.

## Why the RMW remains resident after the first deferred return

The ordinary ROS loader held an extra reference to the RMW (loader.txt).
Closing one explicit handle therefore did not test actual unloading. The
direct binary omits rclcpp and the RMW dispatcher and resolves the RMW
entry points via dlsym. Without the residency change, closing the last
RMW handle after draining worked. Closing before or racing the last
return stalled in four of four attempts (direct-before.txt). The thread
joining the worker during unload can hold the loader lock while the
worker needs the loader to release a finalizer library.

The first asynchronous return now marks the RMW itself RTLD_NODELETE.
The worker sleeps when idle. An application that ever triggers this path
must restart the process to load a replacement RMW. Type support is still
released separately. The ordinary control that returns the loan first
unloads the RMW. These are Linux/glibc tests. Worker creation failure,
loader resource exhaustion, and failed return ioctls are separate risks.
The pressure fixture only rejects C++ operator new on the closing thread.

## Reproduction

Use the ../driver-review fixture and its exit-vm wrapper with the kernel
from 1db3731d0. The top-level owners, test, limit, crash, run and all logs
use that kernel and the earlier userspace. The final directory contains
the combined validation. Build the three packages using the earlier
build wrapper, refresh the guest bundle with fullruntime deps, and verify
the installed and bundled librmw_agnocast.so match.

Copy cleanup and cleanup.sh into build/early/generic/life-19183e3 and use
the earlier build wrapper with cleanup.sh substituted for build.sh.
Copy cleanupinstall/loan_reliability/lib/libfinalizer.so and the installed
binaries into /tmp/rmw-life/guest/overlay. Name the check binary cleanup.
Keep the original /lib/check as the earlier history probe.

Run bash final/replay with absolute paths to direct-check, unload-check,
pin-check, ../driver-review/owners, ../qualification/crash, ../qualification/run,
../qualification/all and exit-check. Run fullruntime host-check on the
stock host. Inspect each child result, including the finalization count,
module residency and scenario statuses. A guest poweroff alone proves
nothing. The direct binary checks residency explicitly. The exit test
holds a one-MiB view across normal writer process exit before permitting
a replacement writer to send another sample.
