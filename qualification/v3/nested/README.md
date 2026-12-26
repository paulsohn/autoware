# Does a publisher loan survive nested empty sequences?

Compare Pilot 5 at 8064a21 with the coupled Agnocast 3.0.0 client and
the split native client. The [results](results.csv) measure a second
copy during publication. All three publishers first assign the same
decoded value to a fresh loan on its borrowing thread. That assignment
fills a shared object and can itself copy data.

## Method

Two processes independently decode the test inputs. The reader checks
every received value against its own expected message. The publisher
writes down the address of its loan and every nonempty dynamic sequence
and string before publishing. The reader does the same with the received
loan, using `rcl_take_loaned_message` or native `take()`. In this transport
the same storage is mapped at the same virtual addresses. The fallback
allocates a fresh shared object while the original is still alive.

Only acknowledgments go through the pipe. Each publisher waits for the
reader to release the sample before publishing the next one. No ROS
intra-process shortcut, executor, gateway or serialization on the tested
edge. This isolates the loan decision from callback scheduling. The
native processes load Cyclone DDS for their rclcpp nodes, and use native
Agnocast endpoints for the five measured topics.

The report compares every address after the run, rejecting partial
matches and incomplete traces. Each row gives the number of publications
where the addresses changed in the `p5`, `coupled` and `native` columns.
The result counts publications, not individual heap allocations.
`outer_empty` and `with_empty_footprint` also count messages. `size` sums
outer sequence lengths. Other shape and empty-field counts are totals
across the individual elements. CDR lengths describe fixture sizes only,
not bytes moved in the transport. Process addresses stay in the build tree.

## Inputs

* `tracker_bag` uses all 36 DetectedObjects records from the Universe
  multi-object tracker test bag. `bag_tracker_output` is a new run of
  the archived tracker with the detected_objects channel. It uses 32
  detections within the recorded map to base_link TF interval. The first
  four precede that interval. TF and detections share one timestamp shift.
* `planning_yaml` uses ten PredictedObjects examples from the Universe
  planning tests, including two nested dynamic_object snapshots.
* `fine` and `coarse` are captured from the existing [road replay](../road/README.md).
  It synthesizes four-point polygons from LiDAR clusters, runs the tracker
  and builds ten-point Trajectory references from GNSS samples.
  `derived_*` converts those same poses and headers to nav_msgs/Path.
  These are not recordings of a deployed planner.
* `*_filled` adds one placeholder point to each empty footprint on a
  separate test copy. This isolates the selection rule without sending
  artificial geometry to any Autoware algorithm. Never change application
  geometry to force the fast path.
* The remaining controls isolate individual empty fields in groups of
  100 objects, outer emptiness, and short versus long string storage.

## Repeat

Start in the pilot checkout. This local experiment needs the frozen
`build/crop-loop/original` from experiment/p5-crop-loop, the Lyrical
Docker root and road dataset referenced there, and a fresh
`build/nested26`. Use the extended Agnocast 3.0.0 driver
`EC5AE9753A89A370697274E`. Use the Universe fixtures at ca2ac55cd3
or a checkout matching [their hashes](fixtures.sha256). Clang 21 Release
builds run serially in 6 GiB containers. No quiet-host timings are taken.

```bash
q=$PWD/qualification/v3/nested
b=$PWD/build/nested26
mkdir "$b"
(cd "$b"; python3 "$q/gather.py" "$HOME/workspace/autoware_universe" >sources)
cmp "$b/sources" "$q/fixtures.sha256"
bash "$q/capture"
bash "$q/container" p5 track
bash "$q/container" p5 data
for arm in p5 coupled native
do
  bash "$q/container" "$arm" build || exit 1
  bash "$q/container" "$arm" run || exit 1
done
python3 "$q/report.py" > "$b/first.csv"
for arm in native coupled p5
do
  bash "$q/container" "$arm" run || exit 1
done
python3 "$q/report.py" > "$b/repeat.csv"
cmp "$b/first.csv" "$b/repeat.csv"
```

These [sample hashes](inputs.sha256) identify one capture. New live
captures can have different timestamps and tracker outputs. Reuse the
same binaries and the same captured files for both passes. The measured
libraries are recorded for [Pilot 5](p5.json), [coupled](coupled.json)
and [split native](native.json). The capture validates both road graphs
including MCAP readback. Its timing is deliberately excluded.

See [allocation patterns](PATTERNS.md) for in-place construction, copies,
moves and mixed private and shared fields.
