# Endpoint churn on a continuously occupied topic

In the [previous run](../qualification/limit.txt), one persistent reader
occupied ID 0. Publisher 4,096 failed even though the publisher table
was nearly empty. Both endpoint types incremented the same counter and
the kernel used the subscriber ID directly as a bit index.

Keep the signed 32-bit endpoint ID increasing until S32_MAX, where new
registrations fail before overflow. Reserve a separate bit position for
each live subscriber. Registration, removal and process exit update the
slot bitmap under the global write lock. Release resolves the full ID
under the global read lock before clearing any bit. The extra subscriber
lookup on release has not been benchmarked. No ioctl layout changed.
The IDs are only unique within the lifetime of a topic.

## Reproduce

Use the [qualification fixture](../qualification/README.md), including its
patched Lyrical overlay, guest dependencies and boundary binary. Keep the
earlier driver in /tmp/rmw-life/kmod for comparison. Copy the updated
agnocast_kmod sources to /tmp/rmw-life/id-module, build from that directory
with make -j1 under the memory guard and point the vm script's module copy
at id-module/agnocast.ko. Never install it on the host.

Copy readers and readers.sh alongside the earlier boundary probe under
build/early/generic/life-19183e3. Substitute readers.sh for probe.sh in
the colcon wrapper. Copy readerinstall/loan_reliability/bin/check to
/tmp/rmw-life/guest/overlay/readers. Pass the following scripts one by one
to the updated vm wrapper using absolute paths.

- ../qualification/limit checks early and late return. Require 4,100
  publications in both runs and no failure or reopened line. The old
  fixture also returns status zero when it recovers by reopening.
- test holds one transient-local sample across 8,192 reader creations.
  Each new reader after the first is holding that same sample when the
  preceding ID attempts a stale release. Expect 8,191 rejections. Fill
  the 3,072-reader table, check ENOBUFS, replace one reader, then release
  the final three views in order. Expect one destruction and zero live
  pool blocks after shutdown.
- ../qualification/crash, ../qualification/run and ../qualification/all
  repeat process loss, history and contract tests. Check individual
  result lines as well as the guest exit. See crash.txt, run.txt and all.txt.

Linux 7.0.0-44-generic has CONFIG_KUNIT disabled. These are guest runtime
checks, not a KUnit run or a simulation of 32-bit handle exhaustion.
