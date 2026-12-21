# Pilot 4 small-message attribution

This is a diagnostic experiment on the laptop. Compare the native client
with bundled Agnocast-only CIE, the RMW with standalone CIE and the RMW
with SingleThreadedExecutor. Both ROS arms use the same executable. The
standalone CIE event worker is off. The inherited QoS override applies to
CIE announcements alone. Data subscriptions use KeepLast(4).

## Run

The prepared directory is build/attribution in the experiment checkout.
Run `bash start --check` there to verify the host, frozen inputs and Docker
loader without running any graphs or changing `latest`. A normal launch
performs these checks before detaching. Run `bash start` as the logged-in Docker user, with the screen on,
AC connected, other Agnocast processes stopped and the laptop quiet.
Leave the session logged in. The user service inhibits sleep and idle.
It requires the 7.0.0-44-generic Pilot 4 module with source fingerprint
A4F95CFDB5923B6F25E2BA4. There is no module change inside the run.

Follow `tail -F latest/console`. Request a graceful stop with
`touch latest/STOP`. Interrupted results remain available with status
FAILED. Wait for `cat latest/status` to read COMPLETE. Check latest/host
for available MiB, swap-in and swap-out page counters, display, AC and
driver. The monitor requests a stop after a graph on suspend, a display,
power or module mismatch, or available memory below 4 GiB.

To restore only the launcher, run
`bash experiments/rmw-agnocast/attribution/prepare --restore` from the
checkout root. It backs up the launcher and checks the remaining files
against the original manifest. It preserves earlier results.

To recreate the directory from the checkout root, run
`bash experiments/rmw-agnocast/attribution/prepare` with no existing
build/attribution directory. This requires the local build/soak4 workspace
at standalone 30b1aa2, the released heap hook, the local Lyrical Docker
image and the rootfs path used by build/soak4/build. The launcher shares
the build/native4 lock. Use `bash path/to/attribution/rehearse vm-test`
from build/attribution for a disposable guest check with the existing
soak kernel and initramfs files. Use fresh guest output and live directories.

## Design and limits

Six blocks rotate all six executor orders. Each block runs scalar, IMU,
Path with 64 poses and 4096-byte Image at 10 and 50 Hz, plain and traced.
Two additional controls repeat scalar at 50 Hz and Path at 10 Hz with
publisher CPU 4 and receiver mask 6,8 on distinct physical cores.
Receiver threads may move within that mask. Affinity controls always
follow ordinary placement. Frequency and idle policy remain unchanged.
Each graph has fresh processes and verifies all 60 messages including
the previously retained sample. The analyzer excludes the first 10.
Image uses the default ROS subscription rather than a requested view.

Run `python3 review.py latest` to regenerate these reports.

- summary.csv compares uninstrumented delivery with native per block
  and reports the median of six paired ratios and differences. Check
  the traced/plain ratios before interpreting the traces.
- frames.csv includes preparation, delivery and total latency in ns.
  The probe measures publication just before calling publish and callback
  entry before payload verification. Storage identity is diagnostic.
- stages.csv groups traced samples by receiver path and pools frames.
  Same means that the thread obtaining the driver entry ran the callback.
  Handoff means the thread IDs differ. This is observational, since
  scheduling can influence which thread wins acquisition.
- resources.csv reports process lifetime CPU seconds and context switches
  including discovery, startup and shutdown. Stage 0 is the writer.
  resource_medians.csv summarizes plain runs across blocks.

The Linux x86-64 trace library is preloaded only into traced probes. It
matches successful publish and receive ioctls by entry ID. Publication
front ends at ioctl entry. The last successful poll, ppoll or epoll_wait
return on the receiving thread is a userspace wake proxy, recorded only
between publication and receive entry. It can include unrelated readiness.
The receive ioctl return precedes mapping and admission. The next marker
is a unique successful rcl_wait return exposing the subscription on the
callback thread. Native CIE has no rcl_wait marker. Missing or ambiguous
markers are left blank. Use the coverage counts in stages.csv.
The sender ioctl can overlap the receiver. Do not sum overlapping intervals,
add quantiles or interpret wait return as a kernel scheduler timestamp.

## Rehearsal on 21 December 2026

Built with sequential Release colcon in a 4 GiB container. The initial
guest check rejected the renamed hook. Retaining its installed basename
resolved that startup error. The four-vCPU Pilot 4 guest passed all 60
short graphs, 720 deliveries, 600 after warmup. All traced RMW frames
had a matching readiness marker. Both receive paths occurred under each
ROS executor. Corrupting one entry ID in a scratch copy failed validation.
Guest data is for functionality only. The detached host loader check
passed. The timed matrix is separate.
