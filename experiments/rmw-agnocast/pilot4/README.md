# Pilot 4 native client qualification

This directory records the 20 December 2026 decision on the shared
transport. See [the standalone tag](https://github.com/paulsohn/autoware/blob/v0.1.0-pilot.4/PILOT4.md)
for the package layout, protocol boundaries and guest tests. Older
experiment launchers assume the Pilot 3 transport and driver.

## Evidence

- [Eight-hour guest review](results/endurance.txt). The matched Pilot 4
  driver, released 2.4.1 hook, patched rcl and rclcpp, transport and RMW
  ran alongside the native talker and listener. The native listener logged
  288,050 callbacks. The isolated-prefix follow-up used the guest body
  in `isolated-clients` with the RMW install mounted at /arms/A/install
  and the native install at /arms/B/install. The two prefixes were built
  separately with only the patched ROS libraries in common.
- [Full comparison](results/native.csv). Run 20261220-223046 used the
  7.0.0-44-generic host driver A4F95CFDB5923B6F25E2BA4 throughout.
  Eight rounds alternated A then B and B then A per workload after
  round zero. All 384 composition process maps matched the hashed libraries for the
  coupled or split client, transport, heap hook, rcl and rclcpp. The other probes
  share these prefixes. Per-process maps were not captured for every
  graph. These timings are diagnostic. They do not qualify RMW latency.
- [Eight-byte export crossover](results/export.txt). Run 20261220-234304
  held each ROS receiver build fixed while changing the sender. In the
  uninstrumented runs the two median ratios were 1.022 and 1.023. The
  p95 ratios were 1.026 and 1.039. The AA versus BB comparison changed
  direction between halves of the run. No consistent stage justified a
  code change. Both runs had swap activity. Do not infer equivalence.

A is the coupled Lyrical port at 9174452d. B uses the Pilot 4 client and
transport at standalone revision 30b1aa2. Both used the released hook,
the same patched ROS libraries, the same driver and matching Universe
fixtures. The native comparison had 76 of 105 metrics inside 1.05 on
both median and p95, including 20 of 21 Universe metrics. Ratios are
medians of within-round ratios. The absolute columns show medians of
per-round quantiles. Correlated readiness and copy results share samples.
The single-process native cases still use Agnocast delivery.

The earlier Pilot 3 versus Pilot 4 RMW Path and placement traces were
temporary and lost at reboot. A new integrated timing comparison is
required for any quantitative claim about that transition.

## Repeat on a provisioned laptop

This is the laptop-specific harness. Use a clean directory outside Git.
It needs the local Docker image `local/autoware-migration:awf-buffer-lyrical-zenoh`,
a matching Lyrical root filesystem, Clang 21, GCC 15 headers, Python
with NumPy on the host, a systemd user session, X11 with DPMS, ACAD
power status and an idle Pilot 4 driver. Build the matching standalone
workspace with both clients in an isolated colcon install. The Autoware
prefix must contain the seven Lyrical packages listed in `stage`,
including the Agnocast-enabled wrapper and managed transform buffer.
Assemble those package directories from existing isolated installs.
Do not use a merged or symlink install.

From this directory set absolute paths appropriate to the host.

```bash
export PILOT_INSTALL=/path/to/standalone/install
export AW_INSTALL=/path/to/autoware/install
export LYRICAL_ROOT=/path/to/lyrical/rootfs
export AGNOCAST_HOOK=/path/to/libagnocast_heaphook.so
bash stage "$HOME/native4-run"
cd "$HOME/native4-run"
bash start
tail -F latest/console
```

The archived scripts reconstruct A using `coupled.patch` on copies of
the native packages. This reverse diff is a measurement control. Leave
the installed driver alone during timing. `watch.py` and `start` check
the measured module source ID. For a different kernel verify the module
against the matching build and update the checks before starting.
The service checks input hashes and starts a fresh 4 GiB container for
each round. Keep the monitor on and the laptop quiet. To stop after a
graph use `touch latest/STOP`. Wait for COMPLETE in latest/status.
Run `python3 report.py latest` to regenerate latest/comparison.csv.

After the main run, use `bash focus/start` and follow focus/latest/console.
The first letter identifies the source and the second the receiver.
Each of 12 blocks includes four endpoint combinations with and without
the timing library. The library timestamps entry and return at serialized
ROS publication. The publish call can overlap reception. Do not sum its
duration with latency from entry to the receiver. Restore the prior
driver only after the service exits and all applications have stopped.

The committed results are compact summaries. Raw logs and bags remain
local. The service and topic probes were reconstructed after reboot.
Use only within-run comparisons. The staged replay combines the original
launchers and build steps. Source reconstruction and offline analysis
were checked separately from the timed run.
