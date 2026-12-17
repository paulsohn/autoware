# Final subscriber reference

Use the current candidate, the matched pilot driver and a free
domain 89. From the experiment root, run these sequentially.

```bash
bash experiments/rmw-agnocast/audit-pilot2/release/base.sh
bash experiments/rmw-agnocast/audit-pilot2/release/run.sh
bash experiments/rmw-agnocast/audit-pilot2/release/ros.sh
```

## What actually failed?

Ordinary teardown passed. Each of 250 iterations retired the writer with
two readers still holding a sample. Another thread dropped the final
copy on one reader while the peer released its loan and the writer tried
to reclaim history. All 250 finalizers ran exactly once.

The pilot calls exit on a failed AGNOCAST_RELEASE_SUB_REF_CMD. To test
the policy, [prepare.py](prepare.py) substitutes an error before the ioctl
in a private build. This deliberately leaves the reference bit set. The
original policy exited 1 in all three injected cases. The driver checks
the input before changing that bit. EINVAL can mean the reference was
already gone, so the injected EINVAL case overstates retention for that
condition. No failure was observed on a real release.

## How many samples remained after retiring the writer?

[Results](results.txt) for 64 sequential publications of 4096 bytes at
depth one. Pin counts use outstanding publisher finalizers. The second
reader continued to receive every sample in the surviving processes.

| Policy | First call fails once with EFAULT | Repeated EFAULT | Repeated EINVAL |
|---|---:|---:|---:|
| Log and continue | 1 | 64 | 64 |
| Retry EFAULT once, then log | 0 | 64 | 64 |
| Retry EFAULT once, then stop the reader | 0 | 1 | 1 |

Removing the subscriber cleared remaining references in all surviving
cases. Both the replacement and the peer received sample 65. A batch or
several outstanding loans could leave more than one reference behind.

The [stop experiment](stop.patch) registers routes under a process mutex
and signals the affected route on failure. The last owner can be on
another thread. Returning the ROS loan succeeds before the failure is
reported. At 9ed65eee0 the worker reported it on take after a ready wait,
while a direct reader reported it on wait. The current check requires
both readers to report it on take without a new publication. The ROS probe
covered 30 cycles per mode and acquisition path, including replacement,
300 cycles total. The [current replay](adopted.txt) without injection passed test_ipc
and all 29 RMW tests. The [wait audit](../mapping/README.md#waiting-before-taking)
compares changes to where the direct reader reports errors separately.

Keep the stop policy experimental. A global list adds synchronization
during registration and destruction, changes the transport class layout
and adds an atomic check per receive. The driver has no demonstrated
transient release error. Revisit this decision if a valid release fails
or the driver adds a recoverable error. Logging alone risks accumulating
references for the lifetime of a subscription.
