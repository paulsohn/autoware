# Path delivery and CPU power management

Use the same quiet laptop, extended 3.0.0 driver, stock hook and Lyrical
image as the [placement test](../dispatch/placement/README.md). This
experiment uses the Ryzen 9 8940HX with RDPRU, amd-pstate-epp and acpi_idle.
The host must be on AC with swap off and the internal display on. All
tested CPUs are in the first L3 group. Check CPU IDs, SMT siblings,
limits and display paths before adapting to a different host.

## Inputs and launch

Keep the `ed04333` workspaces for integrated routed loans, the dispatch
application, the placement probes and the deferred-read qualification.
Build the adopted library as described in [the journal](../JOURNAL.md)
at `b91bd0e`. The runner checks the qualified binary and installed ROS
libraries before use. The publisher uses the original integrated RMW
on both sides. Only the receiver changes. The split-core probes are the
traced equivalents of these libraries.

Start in the repository root with fresh output directories.

```bash
p=$PWD/qualification/v3/power
bash "$p/stage"
bash "$p/run" smoke
```

To perform the temporary frequency experiment start this helper in
another ordinary login terminal from the repository root.

```bash
bash qualification/v3/power/limit
```

The helper waits for the first automatic run, requests sudo and applies
3.2 GHz as both limits to CPUs 4, 5, 6 and their sibling threads. It
restores the original ranges when the limited run passes, on Ctrl-C or
after 210 seconds. Keep the terminal open. In the first terminal run
the next commands individually. Wait for the helper to announce that
limits are active before the second command and restored before the third.

```bash
bash "$p/run" auto
bash "$p/run" limited
bash "$p/run" restored-auto
python3 "$p/report.py" build/power-path >build/path-power.csv
python3 "$p/summary.py" build/path-power.csv
```

For an interrupted run, create `build/power-path/STOP` to stop at the
next block boundary. Check all six policies after any interruption.
The original minimum is 1492514 kHz and the maximum is 5386028 kHz.

## Read the results

Each arm sends a 512-pose Path with 80-byte labels. CPU 4 publishes.
The subscriber runs on CPU 5. Only the traced split configuration
moves its acquisition worker to CPU 6. EventsCBGExecutor uses one worker
and bypasses the changed wait path. Standalone CIE uses it. Verify order,
payload, retention and shared storage for every sample.

Each frequency policy has eight rounds. Automatic rounds 1–4 precede
the intervention and 5–8 follow it. Compare with the same round under
the limited policy. Rotate launch order within a round. Use frames
8–55 for statistics. Each 20 ms configuration has 48 measured frames.
The variable schedule uses 5 and 35 ms gaps in repeating groups of four
with equal counts, alternating phase between rounds. Compare the two
24-frame groups inside each process. The longest gap deviations are in
max_jitter_us. Preserve all frames. p95 uses nearest rank.

[Results](results.csv) report microseconds for timing, kHz for sysfs
snapshots and percentages for idle residency. The APERF/MPERF deltas
cover the publisher's borrow through publish return and the receiver's
post-arrival verification work. Use the ratios as indicators of active
frequency. They do not sample the instant of wakeup. The host's
cpuinfo_avg_freq and C3 counters are read at launch boundaries. C3 time
covers the logical CPU, including unrelated work, and cannot identify
which idle state preceded any particular message. Both gap rows of a
launch share those same snapshots. Worker CPU readings are pertinent
only in split mode.

## Isolate C3 residency

After the frequency comparison, keep the automatic policy. Confirm
that state2 is C2 and state3 is C3 on CPUs 4, 5, 6, 20, 21 and 22.
Use the same output tree. Run a short check first.

```bash
bash "$p/run" idle-smoke
```

In a second terminal, from the repository root, start the temporary
helper. It requires sudo and can increase power consumption.

```bash
bash qualification/v3/power/idle
```

Signal readiness from the first terminal. Authenticate in the second
terminal and wait for the helper to confirm that C3 is disabled.

```bash
touch build/power-path/idle-ready
bash "$p/run" shallow
```

The helper re-enables C3 on success, Ctrl-C or after 180 seconds.
Wait for its restoration message and verify the six zeroes before
starting the final controls.

```bash
cat /sys/devices/system/cpu/cpu{4,5,6,20,21,22}/cpuidle/state3/disable
bash "$p/run" recovered
python3 "$p/report.py" build/power-path --idle >build/path-idle.csv
python3 "$p/summary.py" build/path-power.csv build/path-idle.csv
```

The [idle results](idle.csv) add eight rounds without C3 followed
by four after recovery. Use the four preceding restored-auto rounds
and the four recovered rounds as the C3-enabled comparison. Pair by
round number to preserve launch order and gap schedule. C2 and C3
percentages use the same launch interval. The report checks that
the three observed CPUs accumulated no C3 time or entries during
the intervention. SMT sibling settings are checked separately.

After both reports pass, check whether the interval one frame earlier
also matters for the adopted receiver.

```bash
python3 "$p/history.py" build/power-path
```

The [history table](history.csv) uses all four combinations of the last
two scheduled intervals. Each cell contains the median of launch medians
with twelve frames per launch. Current means the gap just before this
publication. Previous means the gap before the preceding publication.
