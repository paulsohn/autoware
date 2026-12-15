# Defer the Agnocast mapping buffer until a mapping changes

We tested a driver change on top of [AWF ea72f8c9](https://github.com/autowarefoundation/agnocast/commit/ea72f8c939fea8290ef8922efdc249e6c6ed4e23).
The local Agnocast experiment branch is `experiment/defer-mapping-buffer`
(commit `b701c943`). [The patch](driver.patch) includes the KUnit assertions.
Both guest drivers report 2.4.2. The laptop's installed driver is 2.4.1.
The comparison isolates the patch on the same upstream revision.

## What changed

The old receive and take commands allocate and zero a temporary publisher array
on every call. A full request needs 1,024 × 24 bytes. The earlier
[capacity experiment](../acquisition-990eb5c/README.md) reduced the request
to 16 entries for diagnosis. This patch keeps the full request and the ABI.

The first lookup holds the namespace read lock. Publisher registration needs
the write lock to set the pending mapping flag. If the flag is clear, the
operation can finish without scratch storage. Otherwise the helper returns
an internal EAGAIN before acquiring a reference or moving the cursor.
The command drops the lock, allocates zeroed storage, and repeats the lookup.
It carries no subscription pointer across the unlock. Allocation failure
returns ENOMEM with the message still available. Existing same-subscriber
serialization in agnocastlib remains necessary.

## Results

The guest used four KVM vCPUs, 2,304 MiB of RAM and Linux 6.12 with
high-resolution timers enabled and DEBUG_ATOMIC_SLEEP disabled for timing.
The two blocks ran baseline–candidate–candidate–baseline and the reverse.
Each driver load exercised three conditions with a 64-pose Path, using
native Agnocast with bundled CIE, rmw_agnocast with standalone CIE, and
an instrumented RMW build for receive and acquisition. The native harness
selects Cyclone DDS for ROS services. The measured native Path uses
Agnocast. The RMW reader ran in ordinary worker mode. Reader library
identities were checked against the fixture for both RMW modes.

All 72 launches verified 60 ordered frames and three shared addresses per
frame (4,320/4,320). The first ten frames of each launch are excluded
from timing. Each [launch summary](timing.csv) gives its first observation,
median and p95. [Per-frame data](frames.csv) retain warmup. The two
instrumented metrics describe the same frames. Acquisition runs from
worker wake to admission, including the ioctl. Native and RMW rows time
publish to callback on separate, uninstrumented launches.

Numbers are microseconds, shown as median / p95. Columns summarize the
four launch percentiles per driver. Deltas are the median of four
adjacent candidate-minus-baseline pairs. The final column counts pairs
where the candidate was faster. Pressure is 50 Hz with intentional
callback stalls, which dominate p95.

| Stage | Hz | AWF | Patched | Paired delta | Lower pairs out of 4 |
| --- | --- | ---: | ---: | ---: | ---: |
| ioctl | 10 | 7.87 / 11.46 | 3.35 / 4.22 | -4.60 / -7.33 | 4 / 4 |
| ioctl | 50 | 3.50 / 4.84 | 1.94 / 3.65 | -1.57 / -1.27 | 4 / 3 |
| ioctl | pressure | 4.28 / 8.23 | 2.21 / 3.61 | -1.58 / -4.23 | 3 / 3 |
| acquisition | 10 | 14.58 / 20.87 | 9.82 / 16.01 | -4.76 / -6.12 | 4 / 4 |
| acquisition | 50 | 5.78 / 10.36 | 4.66 / 13.08 | -1.36 / +2.14 | 3 / 2 |
| acquisition | pressure | 7.76 / 14.34 | 5.17 / 11.94 | -1.20 / -1.89 | 3 / 3 |
| native | 10 | 63.26 / 81.43 | 64.01 / 114.18 | +4.23 / +33.60 | 1 / 1 |
| native | 50 | 36.30 / 66.42 | 36.74 / 66.57 | -1.19 / +2.38 | 2 / 2 |
| native | pressure | 44.56 / 10182.75 | 47.89 / 10186.86 | +1.45 / -9.80 | 2 / 2 |
| rmw | 10 | 101.62 / 155.37 | 104.14 / 136.63 | -1.34 / -21.96 | 2 / 4 |
| rmw | 50 | 73.29 / 99.85 | 70.35 / 128.45 | +4.29 / +28.61 | 1 / 0 |
| rmw | pressure | 74.69 / 10224.41 | 80.30 / 10220.27 | +4.10 / +1.07 | 2 / 2 |

The receive median improved in 11/12 pairs. The benefit survives into
worker acquisition most clearly at 10 Hz. A faster ioctl did not give a
consistent publish-to-callback win. At 50 Hz the RMW callback p95 rose in
all four pairs (+17.96, +5.21, +60.07, +39.25 µs). At 10 Hz it fell in all
four, while the native 10 Hz p95 rose in three. Changes in the median
of the launches can have the opposite sign from paired changes.

Keep this as a driver candidate. Four pairs with 50 timed samples each
give a noisy tail estimate, and guest vCPU scheduling adds variance.
Stage timings and callbacks were taken in different launches. These data
cannot attribute the slower callbacks to any one stage. Before adoption,
repeat with the same two sources on bare metal, log scheduler wakeup
and callback dispatch in the same run, and check native and RMW paths.
A common driver improvement cannot by itself establish a smaller RMW
overhead relative to native.

## Correctness checks

* KUnit on Linux 6.12 under QEMU passed 328/328 on each revision with
  DEBUG_ATOMIC_SLEEP enabled. Two existing tests gained assertions for the
  retry boundary, single delivery and allocation-free empty poll. Neither
  kernel log contained a BUG, WARNING or Oops.
* Each real module passed the IPC test, all 25 RMW contracts, 192/192 burst
  samples across depths 1, 4 and 32, and 90/90 retirement checks including
  publisher process exit. No test was skipped.
* Two readers in one process each received all 52 expected samples across
  startup with one writer, expansion to 17 processes, stable membership
  and replacement of one writer. This exercises more than 16 publisher
  pools without reducing the 1,024-entry request.
* Four independent readers verified 768/768 ordered deliveries per driver
  with 12 successive publisher instances and 16 messages per round.
* A separate guest-only build forced the two mapping allocations to return
  NULL. For receive and take, the first read returned ENOMEM. After clearing
  the fault, the same entry and the remote mapping arrived exactly once.
  With failure enabled again, the next sample and an empty read succeeded.
  A capacity of 1,025 returned EINVAL on both normal builds and the fault
  build. The fault build was excluded from all timing comparisons.
* The first direct probe used one PID and incorrectly expected a mapping
  for its own pool. The driver intentionally omits it. The final probe uses
  a separate publisher process and checks its PID and the exact address.
* Empty receive and take calls also became cheaper. In a tight Python
  fcntl loop, the two baseline receive medians were 1.16 and 1.17 µs,
  versus 0.65 and 0.90 µs. Take medians were 1.23 and 1.21 µs versus
  0.59 and 0.70 µs. Each is the median of 11 batches of 5,000 calls,
  including Python overhead. This differs from waking to receive a message.

See [guest checks](checks.txt) for the individual results.

## Identity and scope

[The manifest](manifest.tsv) records kernel release, module version,
srcversion and file SHA-256. The guest matched the loaded srcversion to
the intended file before and after each group. It waited for the unlink
daemon to release the driver, unloaded it normally and checked that its
sysfs entry disappeared. Immediate unload initially returned EAGAIN.
The guest had no attached host device and all filesystem exports were
read-only. Minimum observed host MemAvailable during the final checks
was 13,389 MiB. No host module or DKMS configuration was changed.

The installed laptop module matched its file by srcversion and the full
GNU build ID note (3b2106d7bc492fae22ce97bca1572e4de7d1556b).
The source IDs of the guest and laptop builds differ. From this directory,
run the following without privilege to check the active module against
the installed file, or pass a specific saved .ko as the argument.

```bash
bash check.sh
```

The patched and unmodified 2.4.2 modules also built against the laptop's
7.0.0-44-generic headers. The first host link was missing agnocast_main.o.
A serial Kbuild retry produced it and linked successfully. The installed
headers lacked vmlinux for BTF. These offline builds were never installed
or loaded. Noninteractive sudo was unavailable. Bare-metal performance,
PREEMPT_RT and full Autoware latency remain open.

## Replay

Use a scratch directory under the existing colcon benchmark build directory.
The archived scripts expect the [executor fixture](../executors-990eb5c/README.md)
and [acquisition profile](../acquisition-990eb5c/README.md) in the original
build layout, an exported Lyrical root named by ../agnocast-lyrical/universe-root,
KVM, QEMU x86-64, static BusyBox, cpio, systemd user scopes, kernel build
tools, GCC 13 and an unpacked Linux 6.12 tree named linux-6.12. The kernel.org
tar.xz SHA-256 was b1a2562be56e42afb3f8489d4c2a7ac472ac23098f1ef1c1e40da601f54625eb.
Use two disposable AWF trees named baseline and candidate at ea72f8c9.
Copy the scripts and config here. The scripts modify the scratch kernel
tree. Only vm.sh should launch init.sh and run.sh inside the VM.

```bash
git -C candidate apply ../driver.patch
bash guard.sh bash suite.sh baseline
cp out/test.log ktap-baseline.log
bash guard.sh bash suite.sh candidate
cp out/test.log ktap-candidate.log
bash guard.sh bash build.sh
bash guard.sh bash fault.sh
bash manifest.sh
bash guard.sh bash vm.sh contracts 'baseline candidate'
bash guard.sh bash vm.sh many 'candidate baseline'
bash guard.sh bash vm.sh readers 'baseline candidate'
bash guard.sh bash vm.sh probe 'fault baseline candidate candidate baseline'
bash guard.sh bash vm.sh bench 'baseline candidate candidate baseline' > bench.log
bash guard.sh bash vm.sh bench 'candidate baseline baseline candidate' > reverse.log
python3 analyze.py bench.log reverse.log
```

Require VM_PASS and check for kernel warnings in each serial log. In the
first timing block, editing the host launcher during the run caused a shell
error after guest shutdown. The guest had completed, emitted the full
archive, passed the identity checks and powered off. The analyzer verified
all frame and trace windows before accepting the data. Keep launch scripts
unchanged during replay.
