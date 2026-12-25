# Randomized publication gaps on Candidate C

## Method

Use the prepared traffic fixture in ../traffic/README.md with original automatic
frequency limits. The existing Pilot driver, heaphook, native client, standalone
CIE, bundled CIE and Candidate C stay unchanged. An isolated colcon package
derives from the traffic source. Keep the full current and previous Image checks,
4 MiB payload, shared storage, application loan, callback CPU 4 and publisher
CPU 8. After nine 100 ms gaps, shuffle ten copies of 20, 50, 100, 130 and
200 ms. Absolute deadlines keep the mean scheduled rate at 10 Hz. Each
repetition shares its seed between native, C and the separately traced C.
Check actual publish spacing within 5 ms, positive time since prior verification,
CPU placement, payload identity, order and rates. Stop between launches with
a STOP file inside the output directory.

The primary sweep has six repetitions. Use pooled median and inclusive p95
over 60 frames per gap and arm. The unit of replication is a launch, not a
frame. sensitivity.csv also compares the two endpoint gaps within each launch,
reporting the median of those differences. Total starts before preparation,
delivery immediately before publish. Diagnostic dispatch goes from RMW wait
return to RMW take entry. Prewait includes publication, notification, wakeup,
acquisition and the remainder of the wait. Posttake extends to callback entry.

## Reproduction

Start at the Image worktree root. Use unused output directories. The idle
experiment assumes the laptop topology and cpuidle state numbering.

```bash
bash qualification/image/gaps/prepare
cd build/image
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/gaps/gaps.py intervals
python3 ../../qualification/image/gaps/report.py intervals
python3 ../../qualification/image/gaps/check.py intervals
systemd-inhibit --what=sleep:idle python3 -Bu ../../qualification/image/gaps/idle.py wake
python3 ../../qualification/image/gaps/report.py wake
systemd-inhibit --what=sleep:idle bash ../../qualification/image/gaps/faults
```

## 2026-12-24 primary result

All 18 launches passed. In all six C runs delivery was slower at 200 than
20 ms. The median paired increase was 32.06 µs for C and 6.06 µs for native.
See intervals.csv for all gaps. The diagnostic increased by 18.74 µs before
wait return, 9.03 µs between wait and take, and 2.88 µs from take to callback.
These separate medians are not additive. The observations implicate multiple
stages. The experiment changes the time between publications, not just the
time that one particular core is physically idle.

The total latency moved differently. C preparation was often longer at
short gaps. At 130 ms the total p95 was 2986 µs. The original protocol
includes frames 10 and 11, which had expensive preparation in all C launches.
Excluding them post hoc lowers this p95 to 566 µs and leaves the delivery
contrast intact. Retain both results. Do not infer a 130 ms threshold or
silently change the warmup window.

## Auxiliary wake control

Three rotations compare no timer, an otherwise sleeping thread on CPU 4
and the same timer on CPU 5 (separate core sharing L3). Only the auxiliary
thread wakes three milliseconds ahead of the scheduled start of preparation.
It records one timestamp and goes back to sleep. It does no ROS work.
The sampler runs on CPU 10 at approximately 4 ms intervals. CPU 4 idle-state
counters are differenced between the first snapshots after consecutive callback
entries. The C3 exit column records whether the counter advanced at least
once. This cannot identify the precise state at publication or exclude
a second sleep after a timer fires. The sampler and timer may perturb timing.
Keep these results separate from the primary sweep.

All 27 auxiliary launches passed. At 20 and 200 ms respectively, C delivery
medians were 56.28 and 86.79 µs without the timer, 45.31 and 76.67 µs with
a CPU 4 timer, and 51.71 and 77.77 µs with a CPU 5 timer. The CPU 4 timer
did not eliminate the contrast. Native's 200 ms medians were 52.6–52.7 µs.
All 1,350 sampled windows recorded a C3 exit. A binary distinction between
entering and avoiding C3 therefore does not separate the two groups. This
does not rule out effects from residency duration or shared CPU resources.
There is no basis here to add a timer to production.

## Publisher page faults

Two additional diagnostic launches used the first trial's schedule and
counted thread minor faults from immediately before borrow to just after
publish. Both passed. See faults.csv. At frames 10 and 11 the C publisher
had 1,024 faults each and preparation of 2.94 and 2.76 ms. The native
publisher had zero at both and preparation of 236 and 225 µs. Native had
already seen 1,024 at frame 8. On this host 1,024 pages of 4 KiB span one
4 MiB payload. This is consistent with first access to fresh pool pages.
It does not identify the exact faulting instruction or explain why the
allocation footprints differ. Record cold-start behavior separately and
predefine a longer common warmup with fault checks before the next suite.
