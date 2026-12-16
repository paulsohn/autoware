# Integrated qualification on the Lyrical laptop

The [stock-driver experiment](../qualification-f174074/README.md) measured the
RMW fallback without history reclamation. Its guest tests used a separate
rclcpp build and did not run Universe. Never combine those results into a
deployment claim. This replay uses a single kernel and userspace combination
throughout each arm on the physical machine.

## Freeze inputs

Use the provisioned colcon and Docker workspace from the
[earlier recipe](../qualification-f174074/method.md) with its generated
qual-f174074 scripts. Use autoware-buffer-clean at a39a35878 for the
prebuilt Universe fixture and autoware-rmw-transport at 6c36e3755 for the
candidate. The candidate runtime packages match f17407482. The production
tree is standalone 63b5ad9. Both use the patched standalone rcl and
rclcpp from rcl-cache/standalone/install. The packaged 2.4.1 heap hook
is intentional in both arms. There is no separate heap hook implementation
change in the selected history candidate.

Compare the source copies in life-19183e3 and rcl-cache/standalone/src
with those trees. Follow the [deployment preparation](../deployment-soak/README.md)
for the Release builds, contract and recovery scripts, soak and traffic
executables. Build the [publisher timing probe](../qualification-f174074/life.cpp)
using the colcon steps in the earlier guest script. Only its binary is
needed. Use a kernel module built from the candidate sources for the exact
running kernel. This replay used 7.0.0-44-generic and the same deploy-module
previously exercised in KVM. The kernel and binary identities are laptop
specific. Review the build inputs before changing any pins after a rebuild.

## Run

These commands assume a fresh output tree. Preserve prior runs separately.
The fail-closed checks in guard.py and manifest are specific to this
qualification. Each arm gets its own output names. The benchmark uses
one Docker container at a time, with memory and swap limits. Keep other
Agnocast applications stopped. A temporary module affects the whole host.
Use a test machine where kernel changes are appropriate.

From this evidence directory run the following as your login user.

```bash
bash prepare
bash negative
bash suite base life path50 path10 straight nominal double fine coarse soak
python3 audit.py base
```

Run the following in another host terminal from this directory. Keep it
open. It waits for switch-ready before requesting interactive sudo.

```bash
bash driver-window
```

Run the following in the first terminal. It verifies that all stock cases
finished and the driver is idle before signaling the helper.

```bash
bash window
```

The helper verifies a private copy of the candidate module by SHA-256,
unloads the packaged module without force and loads the temporary module.
It leaves the system installation untouched. The suite waits for the
candidate driver and device permissions. On completion, the stop marker
requests restoration. The helper also attempts restoration on interruption
or after 30 minutes. If a test fails, let its processes exit and use Ctrl-C
in the helper terminal to restore immediately. Confirm the original driver
is loaded before using the machine for other work.

```bash
bash reference
python3 report.py
OPENBLAS_NUM_THREADS=1 python3 clouds.py
```

The reference script can also be queued before the window closes. It
waits for stop and the stock driver, runs the mismatch controls and then
runs the separate native Agnocast reference using the bundled CIE.
The reference uses the original native fixture ROS libraries recorded in
the native script. Its driver lacks deferred history support by design.
Native application processes use the original native transport. Ordinary
ROS parts of the native fixture still use Cyclone DDS.

## What the guard checks

- Before and after each workload, read the loaded module source version
  and GNU build ID. Query ioctl 36 inside the container. The stock arm
  expects the unsupported result. The candidate requires successful
  deferred history support. Both drivers identify themselves as 2.4.1.
- Hash the five userspace binaries and compare sampled process mappings
  with the expected inodes. Sample after the final overlay is selected.
  An initial development check caught a setup CLI using the intermediate
  rclcpp before the workload started. That pilot has no acceptance marker.
  Preserve the number of observed processes with the complete library set.
  Sampling every 200 ms cannot establish the identity of every short-lived
  process. The monitor contributes to container-wide CPU measurements.
- Require crop and synchronization plugins for the Universe graphs. Check
  the advanced matcher in road logs, loan addresses in Path, expected
  groups in synchronization and live payload checks plus MCAP readback.
  The report requires the evidence from every declared arm. It cannot
  promote a successful guest or a stock compatibility run in place of
  an integrated candidate.
- Measure the same workload boundaries as the earlier suite. Report
  medians of run p50 and p95 values. Compare only within this replay.
  Sequential driver windows can differ in load, frequency and thermal
  state. Use the counts and order analysis alongside timing.

## Excluded trials and retries

The native sync launcher resolves the hook through the agnocastlib
package. A first run found a different build there. The native runner
now mounts the pinned hook read-only over that file inside Docker.
The [rejections](rejected.txt) include that mismatch and the reverse
driver control taken while the candidate was loaded. See also the
[stock driver negative controls](negative.txt).

Keep a failed case's directory, logs, check output and completion markers
separate from complete trials. Record missing frames even after a
successful retry. The runner skips accepted cases within one replay.
For a new replay archive both scratch directories before preparation.
