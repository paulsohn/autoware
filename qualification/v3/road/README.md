# Replaying the road comparison

The **Buffer-aware profile** is the default Pilot 5 road benchmark.
Use the [primary replay procedure](optimized/README.md#repeat) and
[results](optimized/rounds.csv). Pilot 5 requests shared inputs at both
crop and synchronization. All stacks transform a private XYZIRC cloud
in place. The CPU control changes only the crop subscription. It still
shares the synchronizer input.

This measures an application that follows the [zero-copy contract](../../../ARCHITECTURE.md#application-contract-for-zero-copy-delivery).
The benchmark rejects unexpected storage so that a fallback cannot pass
as a shared-input measurement. Real applications should handle a copy.
The handoff still creates a private copy, and both native graphs use
Cyclone DDS downstream.

## Prerequisites

This replay depends on the archived Lyrical Docker environment, sensor
data and installed prefixes in and referenced by `build/bench-c798abf`.
It cannot bootstrap a new laptop from the patches alone. Use the extended
3.0.0 driver with srcversion `EC5AE9753A89A370697274E`, AC power, display
on, swap off and an idle device. Run from the pilot checkout. Choose a new
directory for each repeat.

## Reading the results

In the CSV, rounds start at 1. Log directories start at 0. Compare only
matching grid and round pairs with two validated results. Take the
median of the per-round latency ratios, separately for p50 and p95.
Readable and private latency start immediately before publishing the
first of three clouds. Cloud, cluster and tracker latency include input
preparation. CPU includes launch and verification.

## Historical synchronizer-only comparison

Use `--historical` to reproduce the [previous comparison](rounds.csv).
The original c798abf graph requested an obsolete backend and used a
per-point converter. This profile isolates the synchronizer correction
with CPU crop input on Pilot 5. Its `cpu` arm also uses CPU input at
synchronization. Keep these results separate from the primary profile.

| Arm | Synchronizer input | Conversion |
| --- | --- | --- |
| legacy | Original Pilot 5 fallback | Per point |
| cpu | Pilot 5 with CPU input | Bulk XYZIRC |
| p5 | Pilot 5 with the current Agnocast Buffer | Bulk XYZIRC |
| native | Refactored native client with a wrapped loan | Bulk XYZIRC |
| coupled | Coupled 3.0.0 client with a wrapped loan | Bulk XYZIRC |
| cyclone, zenoh | CPU input on the selected middleware | Bulk XYZIRC |

Compare legacy to cpu to estimate the conversion effect, then cpu to p5 to
estimate the effect of sharing the input. Only the latter uses identical
rebuilt binaries. The shared converter keeps the owner through its last
read. It still writes the converted output. The downstream handoff makes
a private copy in every arm. A shared input does not imply a zero-copy
pipeline. Both native arms use Cyclone DDS downstream.

```bash
bash qualification/v3/road/prepare --historical road-historical
cd build/road-historical
bash build
bash start-unit road run
tail -f road.log
```

After the final timestamp, stop tail with Ctrl-C. Check the manifest
and export from the same directory.

```bash
sha256sum --quiet -c inputs
cat smoke/completion.json
cat measure/completion.json
cat measure/failures.json
python3 -B ../../qualification/v3/road/report.py . --historical >rounds.csv
```

The runner checks the loaded libraries, payloads, MCAP readback and actual
converter counts. Each full replay expects 120 complete three-sensor
groups. Shared arms require 360 shared inputs and zero CPU inputs.
The CPU controls require the reverse. The historical converter has no
storage counters. An invalid timed run leaves its evidence in place
and the schedule continues. Inspect the failure lists even after a clean
runner exit. UDP counters cover the container, so they cannot identify a
specific topic.

The archived six-round timing used the original single-snapshot library
sampler. The preparation script now also applies `sampler.patch`. This
keeps polling the synchronizer executable when its RMW loads before
its component. To reproduce the original sampling behavior, reverse
that patch in the fresh repeat directory before running the build.

```bash
patch -R -p1 --fuzz=0 <../../qualification/v3/road/sampler.patch
```
