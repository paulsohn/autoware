# Deferred cleanup under transient resource failures

Use the [cleanup guest](../cleanup-review/README.md) with the same kernel
from 1db3731d0 throughout. This fixture injects failures into one test
executable. It does not replace a host library or load a host driver.

## Repeat

From this directory set `x` to the absolute life-19183e3 scratch directory
from the cleanup review. Run `bash prepare "$x"` to add the fault executable
to the existing colcon fixture. Build it with the cleanup-build wrapper and
copy `$x/cleanupinstall/loan_reliability/bin/fault` to /overlay/fault in the
guest filesystem. Keep the existing libfinalizer.so. Use identical test
binaries and kernel for both iterations.

From the experiment root, use the earlier memory-limited wrappers to build
agnocastlib and rmw_agnocast from c396d7645, then from the candidate.
Refresh the guest with fullruntime deps and compare both bundled libraries
with testinstall before booting. Set `p` to this directory's absolute path.

    bash experiments/buffer/run-limited.sh bash /tmp/rmw-life/exit-vm "$p/check"

Inspect each RESULT independently. The shell can finish successfully even
when a child aborts. For regression coverage substitute cleanup-review's
pin-check, direct-check and exit-check, then qualification's run and all.
Run fullruntime host-check separately against stock 2.4.1.

## How to read the result

The reader holds value 123 while the application destroys the publisher
and closes its own plugin handle. At that point the plugin must still be
loaded and its finalization count must be zero. After the reader releases
the view, expect one finalization per message and an unloaded plugin.

- **control** runs without injection.
- **thread** rejects the first worker start with EAGAIN. **thread_pressure**
  also refuses C++ allocation on the closing thread.
- **retry** rejects two starts. The next publisher with an outstanding
  sample must recover both queued finalizers. No progress is guaranteed
  while there is no worker and no subsequent deferred return.
- **initial** and **worker** inject EINTR before the first or second
  remove-and-release ioctl reaches the kernel. This simulates an interrupted
  operation. The experimental driver uses a non-interruptible lock and we
  have not seen this error in normal traffic.

On the baseline the control passed. Every injected case found a readable
sample with zero finalizations and an unloaded plugin. The fixture aborted
on this invariant violation. Its generic exception text “early finalization”
does not mean a destructor actually ran. In retry the old code only
attempted one start before abandoning the work.

The candidate keeps the plugin alive in all six cases. The worker retries
EAGAIN once and keeps the queue for a later start on failure. The transport
retries EINTR only. A copy-to-user fault can occur after history changes,
so retrying every error would not guarantee recovery. Unsupported drivers
still use the older unregister path. Neither this ioctl nor the RMW worker
exists on the checked AWF main baseline c6eef4de.
