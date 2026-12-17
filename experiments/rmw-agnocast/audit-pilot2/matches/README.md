# Match callbacks after descriptor exhaustion

From the experiment root, use the matched pilot driver and a free domain
89. Run these commands in order.

```bash
bash experiments/rmw-agnocast/audit-pilot2/candidate.sh
bash experiments/rmw-agnocast/audit-pilot2/matches/compare.sh
bash experiments/rmw-agnocast/audit-pilot2/matches/extended.sh
```

The [observer](check.cpp) creates a publisher with a matched callback.
Both processes use the same RMW build. After warming up the executor,
the observer fills its descriptor table at a soft limit of 128. The peer
then creates a subscription and keeps it alive. The observer releases
the filler descriptors after 200 ms and spins for 500 ms. It prints the
current subscriber count and the number of positive match callbacks.
The peer then creates a publisher on another topic and the observer
checks again. The control leaves all descriptor slots available.

GraphWatch consumes an inotify event before reading the graph. If opening
a graph record fails with EMFILE, the cache is marked for a full scan.
A synchronous count query can rebuild it. The original watcher then slept until another graph event
arrived, leaving match callbacks out of date on an idle graph.

## Recovery policies

- [Retry once](once.patch) schedules one extra poll after 50 ms.
- [Back off](backoff.patch) starts at 50 ms, doubles to a one-second cap
  and returns to an indefinite wait after a successful inventory read.
  Graph changes and shutdown can interrupt the wait. The first error is
  logged. The pilot retries inventory errors matching EMFILE or ENFILE.
  Only EMFILE was exercised.

The pilot uses backoff. The comparison script reverses that change in a
build directory to reconstruct the original and single-retry versions.
The extended test uses the installed pilot directly. A retry rebuilds
current state. It cannot reconstruct a peer that joins and leaves during the outage.
Continued exhaustion adds periodic work per affected node. A busy graph
can still trigger earlier attempts. Neither variant changes the data path.

## Results

[Observed positive callbacks before the unrelated graph change](results.txt)

| Policy | Normal | 200 ms exhaustion | 2.2 s exhaustion |
|---|---:|---:|---:|
| Original | 1/1 | 0/5 | Unmeasured |
| One retry | 1/1 | 0/5 | Unmeasured |
| Backoff | 1/1 | 5/5 | 5/5 |

The extended run allows 1.5 seconds after release and includes its own
normal control. Count queries returned one in every case. After the
unrelated change all observers reported exactly one positive callback.
The [adoption replay](adopted.txt) labels the installed pilot as candidate.
This concerns notification of a persistent match. The probe did not send
payloads or measure latency.
