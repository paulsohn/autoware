# Hybrid storage qualification

Compare unchanged Pilot 5 at 8064a21, selective visitors at 02b176c and
the hybrid visitors. The latter two use the same transport and RMW
binaries. The only library changes between them are the generated
companions. The split native client remains a separate consumer of the
transport. It has no dependency on storage visitors.

## Reproduce

Use the [parent prerequisites](../README.md#reproduce), the same frozen
Lyrical and Autoware inputs, and an empty build/storage27. To recreate
the selective control, first run the parent preparation, transport and
generation steps at 02b176c in a separate worktree. Copy only the five
companion installs to the current worktree. The example assumes the
older worktree is at ../selective.

```bash
s=qualification/v3/nested/storage
b=build/storage27
bash "$s/prepare" /path/to/autoware_msgs
mkdir "$b/selective"
cp -a ../selective/build/storage27/install/{nav_msgs,std_msgs,sensor_msgs,autoware_perception_msgs,autoware_planning_msgs} "$b/selective/"
bash "$s/container" transport
bash "$s/container" native
bash "$s/container" smoke
bash "$s/container" generate
bash "$s/container" middleware
bash "$s/container" tests
bash "$s/container" tests visitors
bash "$s/container" faults
bash "$s/container" patterns
bash "$s/container" replay
bash "$s/container" cost
bash "$s/compare"
python3 "$s/compare.py"
bash "$s/compare" --hybrid
python3 "$s/compare.py" --hybrid
python3 -Bu "$s/hybrid/graphs.py" --stage
```

The default comparison writes to the parent directory and uses the
missing-library control. The second writes here and substitutes selective
visitors for that control. In both, the launcher calls the currently
installed visitors `generated`. The hybrid CSV files call them `hybrid`.
Run the graph script without `--stage` to resume the same binary set.
Use a fresh staging directory after changing binaries.

## Checks

- Clang 21 Release builds ran sequentially. The transport return test
  passed. Both CTest runs passed all 44 tests, including the run with
  std_msgs and sensor_msgs visitors available.
- One isolated process failed each allocation in turn. The original
  value survived seven failures during typed copying and five during
  selective repair. The test uses a 512 KiB fixed member under a
  256 KiB stack limit. It does not preload the heap hook.
- The [two-process checks](storage.csv) ran in both orders. All 1,000
  allocation patterns and 2,039 replay messages per arm per pass arrived
  intact. Both visitor policies kept all roots and all 540 observed
  shared siblings per pattern pass. Pilot 5 and the missing-library
  control replaced 600 pattern roots and 94 replay roots. Keeping a
  root does not imply that private payloads avoided a copy.
- In each fault pass, the writer recovered 20 exceptions after a partial
  header repair. It also rejected all 40 false success reports from a
  visitor that left a private live or reserved footprint. Reinspection
  selected a new loan in all 60 cases. The test also supplied mismatched
  type hash versions and message sizes. These checks assume the fallback
  still has enough memory to allocate its replacement.
- The split native client replayed all 2,039 messages on the new transport
  with matching writer and reader addresses. This verifies compatibility
  for that fixture. Native publication has no automatic repair policy.

## Publisher work

Medians of six matched [blocks](blocks.csv), in µs per publish call.
Each case has 20 warmups and 200 measurements in every block. All six
launch orders ran with the writer on CPU 4 and reader on CPU 6.
Preparation, acknowledgment and dispatch are excluded. See the
[full results](cost.csv) for thread CPU time and all allocation patterns.

| Median / p95 | Pilot 5 | Selective | Hybrid |
| --- | ---: | ---: | ---: |
| 512 poses, shared | 8.88 / 9.13 | 8.74 / 9.15 | 8.61 / 8.97 |
| 512 poses, one private frame ID | 25.19 / 26.31 | 11.05 / 11.33 | 11.05 / 11.65 |
| 512 poses, fully private | 25.42 / 27.05 | 27.26 / 30.42 | 23.72 / 25.85 |
| 100 detections, shared | 7.02 / 7.28 | 4.66 / 5.18 | 4.75 / 4.99 |
| 100 detections, one private footprint | 25.62 / 27.42 | 5.53 / 5.85 | 5.62 / 5.91 |
| 100 detections, fully private | 25.86 / 27.98 | 13.33 / 14.56 | 12.20 / 13.00 |

The typed copy recovers the fully private Path regression. Inspecting
mixed storage has a small cost. Combining classification with the initial
enclosing-range check would require more information than the endpoints
of that range provide. Keep the extra traversal on failed inspections.

## End-to-end measurements

The [graph results](graphs.csv) retain launch-level median, inclusive p95
and process CPU seconds. CPU time covers the complete launch, including
startup, and repeats on each metric row. Compare a single row per launch
when totaling CPU. Timing fields are in µs even when the original column
name includes `_ns`.

The harness checks the input manifest, copies the frozen fixture, and
replaces only the candidate transport and RMW libraries. It stages the
companion libraries in the RMW search path to avoid replacing any
application typesupport. The application executables stay the same.
Every launch checks the extended driver, AC power, display, memory and
suspend status. The runner validates the mapped libraries against the
staged files. Keep the same binary set when resuming.

The frozen road harness needed the installed v3_payload path and the
current Path and Trajectory loan identity expectation. The initial cloud
preflight saw 59 shared payloads after warmup, but its library sampler
ignored component containers without the crop plugin. The standalone
cloud case loads libprobe.so. We required that library explicitly and
restarted the matrix from block zero.

- Six orders rotate all three stacks. At 50 Hz, each launch sends 60
  samples and timing excludes the first ten. The Path has 512 poses.
  The Trajectory has 128 points. The 4 MiB Image and the loaned PointCloud2
  use explicit read-only Agnocast Buffer views. Their payload addresses
  must match after warmup. Their byte storage uses the existing Buffer
  path. These controls cannot demonstrate a visitor speedup.
- The branched crop case exercises two outputs. Each road grid runs in
  three orders with every stack in each position once. The road fixture
  times all 120 frames. It requires shared views for all 360 crop and
  360 synchronization inputs, and verifies the MCAP before discarding it.
  Downstream nodes use a mixture of publisher APIs. Loading a companion
  does not prove a node submitted a mixed loan.
- The [CPU placement control](pinned.csv) repeats Path and Trajectory
  across the same six orders. Launch it separately.

```bash
python3 -Bu "$s/hybrid/graphs.py" --pinned --stage
```

The writer inherits CPU 4 and the reader CPU 5. Each callback records
its CPU. The harness checks both root and payload identity on every
frame. It separates the interval from the publish call to the source
timestamp, then to admission, then to callback entry. The first interval
is part of the publish call, not its full duration. This control does
not change machine power settings or set a deployment requirement.

## Interpretation

All 108 graph launches passed. The table reports medians of launch-level
statistics. Each pair shows median / p95 in µs, except the road rows in ms.

| Measurement | Pilot 5 | Selective | Hybrid |
| --- | ---: | ---: | ---: |
| Path delivery | 99.30 / 138.16 | 96.29 / 137.36 | 92.63 / 144.02 |
| Trajectory delivery | 125.55 / 136.54 | 112.93 / 145.61 | 90.25 / 141.87 |
| Image view delivery | 102.77 / 129.13 | 100.22 / 121.91 | 100.82 / 124.94 |
| PointCloud2 readable | 118.31 / 150.35 | 117.90 / 146.85 | 114.24 / 141.59 |
| PointCloud2 copied | 165.28 / 200.38 | 164.89 / 198.49 | 159.26 / 194.58 |
| Branched crop, main sink | 678.53 / 1041.73 | 799.25 / 1043.81 | 629.22 / 1007.88 |
| Fine grid, tracker (ms) | 51.31 / 55.80 | 51.11 / 55.16 | 51.11 / 55.22 |
| Coarse grid, tracker (ms) | 26.62 / 32.11 | 26.70 / 31.77 | 26.64 / 32.08 |

The unpinned Path and Trajectory delivery p95s rose 4.2% and 3.9% from
Pilot 5. Their total p95s including preparation were nearly unchanged.
The fine-grid handoff also had a higher p95, from 5.72 to 6.15 ms to
first read and 6.51 to 7.01 ms through the private copy. Neither tracker
showed the same increase. Only three launches per grid were measured.

All 36 pinned launches passed. Path delivery was 112.03 / 138.89 µs
on Pilot 5 and 112.70 / 131.78 µs on hybrid. Trajectory was
117.24 / 135.10 and 112.46 / 132.56 µs respectively. The median of
the six paired p95 ratios was 0.998 for Path and 0.963 for Trajectory.
These ratios differ from dividing the table medians. On Path, three
orders favored each build at p95. The earlier increase did not repeat.

The median interval to the source timestamp fell from 9.15 to 8.19 µs
for Path and from 8.05 to 7.59 µs for Trajectory. Dispatch alone varied
more than this. The control does not establish that placement caused the
earlier variation. Publisher-only measurements give the strongest
evidence for the repair policy. The graph checks support adoption without
a general end-to-end speed claim.

The extended driver remained EC5AE9753A89A370697274E. The lowest
pre-launch host MemAvailable across graph and placement runs was
19,214 MiB. Library checks confirmed identical RMW and transport files
between both visitor policies, with the five companion libraries differing.
These targeted checks do not replace a fresh full campaign or endurance run.
