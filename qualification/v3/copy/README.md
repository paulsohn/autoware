# Private Image and nested Path attribution

Start from the [profile workspaces](../profile/README.md) on f1c80a6
with the same host driver. The diagnostic builds use fresh copies of the
qualified and packed workspaces and the MessageInfo probe. Run all builds
to completion before sampling. The stage script derives the launch and
measurement scripts from the previous profile to preserve its controls.

```bash
q=qualification/v3/copy
bash "$q/build"
python3 "$q/stage.py"
bash build/copy-run/run smoke
```

Set SMOKE to the absolute directory printed by smoke. Reserve a quiet
host, then run the following. Set RESULT to the printed measurement path.

```bash
SMOKE="$SMOKE" bash build/copy-run/run measure
python3 "$q/report.py" "$RESULT" >copy.csv
```

Base and packed use the uninstrumented RMW libraries from the earlier
campaign, six paired runs each. The copy-trial and copy-profile-packed
builds add markers for four rounds. Each launcher validates 60 frames
at 10 Hz and the report excludes the first ten. Each p95 is the third
slowest of 50 observations. Ratios are medians of corresponding round
ratios against base or copy-trial. The native baseline was measured
separately in the preceding profile.

The diagnostic codec records timestamps in a bounded thread-local
array and writes after the loop. In Image, reserve explicitly reserves
capacity before vector assignment. This changes the measured code path.
Assign includes copying and any first-touch overhead. Before starts at
queue admission and after ends at callback entry. Path reserve measures
the generated resize operation, including pose construction. Assign
includes the sequence element loop and nested string assignments. Before
starts at publish entry and after ends at the writer stamp. These
intervals include marker overhead. The Path comparison holds 512 poses
fixed and varies each frame ID between 80 bytes, nine bytes and empty.

In the CSV, time units are microseconds. The rows marked all and slow3
cover all measured frames and the three highest delivery latencies per
launch respectively. Faults, switches and migration count frames with
a minor fault, an involuntary context switch or a different ending CPU
inside the marked interval. CPU measures thread CPU time over reserve
and assignment together. These counters do not cover scheduling outside
that interval or identify cache misses. The report uses medians of
per-launch statistics. Never sum independently calculated percentiles.
