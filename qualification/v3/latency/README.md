# Where does a loan spend time?

These diagnostics target a single idle subscriber at 50 Hz. They do not
change the installed pilot or provide a supported alternative wait policy.
Use the [routed-loan builds and passing gates](../routing/README.md) at
`dc25ca3`. Keep the extended 3.0.0 driver and stock hook loaded. The runner
checks the module, hook, memory, source and library identity before timing.
Use a quiet host. Run from the repository root with fresh output directories.

```bash
set -o pipefail
q=$PWD/qualification/v3/latency
bash "$q/stage"
bash "$q/stage-detail"
bash "$q/run" smoke matrix | tee build/latency-smoke.log
smoke=$(head -1 build/latency-smoke.log)
SMOKE="$smoke" bash "$q/run" measure matrix | tee build/latency-measure.log
matrix=$(head -1 build/latency-measure.log)
bash "$q/run" smoke detail | tee build/detail-smoke.log
check=$(head -1 build/detail-smoke.log)
SMOKE="$check" bash "$q/run" measure detail | tee build/detail-measure.log
detail=$(head -1 build/detail-measure.log)
python3 "$q/report.py" "$smoke" "$matrix" "$check" "$detail" >build/latency.csv
python3 "$q/report.py" --compact "$smoke" "$matrix" "$check" "$detail" >build/summary.csv
```

The patches apply only to disposable colcon workspaces. Run the probes
only as supplied. The fixed arrays assume one topic, one publisher, one
subscriber in another process, one outstanding publisher loan, and up to
60 messages. Processes flush their timestamps at teardown. Use the same
host clock for all processes. A clock adjustment can invalidate a run.

## Comparisons

- `base`, `route` and `native` use the previous staging implementation,
  routed implementation and split native client without middleware tracing.
  The ROS application uses standalone CIE. Native uses its bundled CIE.
  Each callback checks the received data and keeps one sample across calls.
- `trace` instruments the default competing receiver. `worker` omits the
  executor's opportunistic poll. `direct` selects the existing poll-only
  option on the measured topic. `single` keeps competition and substitutes
  the single-threaded ROS executor. Use the thread IDs to identify who
  admitted the sample. A worker win may occur while the executor is awake.
- `stage` and `skip` use the traced library with local staging or a shared
  root without routing subsequent allocations. The latter must fall back
  to copying a long private string. Do not deploy these switches.
- The second pass adds timestamps around IPC publication and receive,
  then follows the callback through rclcpp. Compare `client` with `cpp`.
  `alternate` cycles all six permutations of three loan strategies on the
  same publisher. Only use it with the IMU fixture. The writer's sequence
  determines the next policy, which assumes a successful send on every
  iteration. Failure or a second outstanding loan invalidates the model.

## Reading the output

All intervals are wall time in microseconds. Each round normally excludes
10 warmups, then uses the median and nearest-rank p95 of 50 frames.
The summary takes the median across six rounds in alternating arm order.
The alternating publisher instead drops six frames, leaving 18 adjacent
triplets per round. Its signed contrasts are medians of differences within
each triplet. The label lengths are byte counts. Check the actual address
of the string data against the message extent on this ABI.

`prep` includes `borrow` and `fill`. `construct` includes the root loan and
initialization. `book` includes closing the initial scope and registering the
loan. In the local policy, IPC storage and its control block are allocated
later during publication. `delivery` starts just before publish and ends at
callback entry. `total` also includes preparation. Publication can return
after a callback starts.

The common receive timeline runs from entry to IPC publication to the
winning poll return (`wake_ipc`), receive setup, receive and mapping,
then the rest of dispatch (`after_map`). The first interval includes
sending and scheduling. The IPC call can overlap it. On ROS, `resume`
starts at the queue timestamp and ends just before rmw_wait returns.
`notify` can overlap it. `select` includes everything between that return
and entering the RMW take. `callback` spans take completion through user
callback entry. Grouping by which thread won is observational. A fast
thread can win precisely because it was already scheduled. Never add
independent percentile estimates or treat their difference as a causal
estimate of scheduler time.

The archived [summary](summary.csv) contains the compact output. Empty
cells denote an interval unavailable for that arm. Rows ending in
`-self` and `-handoff` separate executor and worker admissions. For these
rows `frames` is the median per-round count and interval medians use
rounds with at least five such frames. The full report shows individual
rounds. `shared-local` and `shared-unscoped` are paired differences.
`to_stamp` spans preparation start through the RMW source timestamp.
`pre_send` starts at publish entry and ends at that same timestamp.
