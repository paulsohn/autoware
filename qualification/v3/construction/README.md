# Where does the dynamic loan cost come from?

These are restricted experiments against 72e796f. Never install the
test middleware. It bypasses private staging only for a fixture Path
publisher on /payload_0 with SCOPE_PROBE set. That publisher relies
on the fixture for safe construction. The default 43 contracts run
with the bypass disabled. They do not qualify the bypass.

Use the [Path workspace](../path/README.md), the extended 3.0.0 driver
and the offline 3.0.0 control crate from the [allocation experiment](../recycle/README.md).
The scripts create fresh build directories and leave the pilot intact.
Run one at a time from the repository root.

```bash
q=qualification/v3/construction
bash "$q/stage"
bash "$q/fixture"
bash "$q/run"
python3 "$q/report.py" "$(head -1 build/path-scope/measure.log)"
bash "$q/batch"
bash "$q/interval"
bash "$q/follow"
python3 "$q/report.py" "$(head -1 build/path-span/measure.log)"
```

For historical data use the two archived build directories.

```bash
python3 "$q/history.py" ../rmw-agnocast-pilot5/build/pilot5 build
```

History uses nearest-rank p95 over frames 10–59 (the older scripts
interpolated), then the median across launches. It compares different
sessions and driver builds. It cannot isolate a version effect.

## First comparison

Use six balanced rounds, 512 poses, 80-byte labels at 10 and 50 Hz
and nine-byte labels at 50 Hz. Native uses bundled CIE. ROS uses
standalone CIE. In every run the subscriber verifies every pose,
retains a loan across callbacks and rechecks the preceding sample.
The same-address field compares the transmitted and received array
addresses. It cannot detect copies before the transmitter recorded
the address.

* Base uses the unmodified pilot and a private publisher loan.
* Direct fills a shared message under an explicit allocation guard.
  The guard ends immediately after fill. This is the unchecked ceiling.
* Checked adds a pool lookup for the vector and each nested string.
* Move fills a local root with shared nested data. Check the entire
  pose vector and move it into the loan. The fixture assigns the
  root timestamp separately. Its root frame ID stays empty.
* Copy fills a private root and uses generated C++ assignment into
  the shared loan. This tests a typed alternative to introspection.
  Destruction of the private root also occurs before submission.
* Mixed (smoke only) swaps one private string into alternating samples
  to verify copy fallback. Short strings fit inside shared poses.

The fixture records the publication boundary before the additional
checks, copy or move. Use total latency as well. Borrowing and filling
the shared loan can move work into preparation. Control timing starts
at the ordinary publish boundary. These are mechanism comparisons,
not optimized implementations of a portable API.

## Follow-up

Span checks the vector allocation before visiting it, then reduces
all nested string ranges to their smallest covering interval. Testing
that interval once is valid for this single contiguous pool. Range
membership alone proves neither ownership nor lifetime. This requires
a valid C++ object, exclusive access, known layout, initialized
elements and separately handled root fields. Generic introspection
cannot confirm backing capacity of an empty vector. The mixed smoke
also exercises an exception, cancellation and publication on other
threads after the construction guard unwinds.

Compare span and move against the same controls in two reversed
order pairs. Single and events replace CIE with SingleThreadedExecutor
and one-worker EventsCBGExecutor respectively. Batch defers shared
frees during one synchronous publish and drains up to 64 pointers
under one allocator lock. Only this arm uses a private hook. Its
stack queue requires non-reentrant use. It can delay reclamation
until publish returns. Do not infer allocation-side savings or
concurrent allocator safety from this trial.

## Planning message check

Use the Lyrical tracker and perception replay installs in the adjacent Autoware
experiment. Copy only its generated Autoware message packages into
the disposable fixture overlay. The manifest includes their libraries.

```bash
bash "$q/planning"
python3 "$q/report.py" "$(head -1 build/plan-probe/measure.log)"
```

This separate experimental library selects only the two planning
fixture types and topic. Both use a map header, 128 or 512 generated
points and the same 50 Hz schedule. Trajectory has one flat array.
PathWithLaneId has left and right boundaries and a dynamic sequence
of lane IDs in every point. Every fifth point gets a second ID.
Check the mapping interval for the nonempty sequences and the header
string before publishing. The receiver verifies all populated values.
These are synthetic inputs to genuine message types. No planner node,
real map or recorded vehicle trajectory was exercised.
