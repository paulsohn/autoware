# Retrying subscription creation after EMFILE

Build the matched candidate and run the following in the experiment checkout.

```bash
for run in 1 2 3; do
  bash experiments/rmw-agnocast/audit-pilot2/creation/run.sh
done
```

The isolated process warms up a reliable subscription, sets a soft limit of
128 and fills the descriptor table. Freeing zero or one slot exercises IPC
route creation. Two slots allow both routes but leave no descriptor for
the graph lease. Three slots allow the lease but leave no descriptor for
the worker stop event. The probe checks that creation fails, releases
the filler descriptors and verifies that no match remains. It then
recreates the subscription and takes a fresh message.

[Three runs](results.txt) completed all 300 replacement cycles. Each began
and ended with 87 free slots below 128. An immediate check failed in the
first exploratory run. Sampling during graph activity can include an open
record. The final check allows up to one second for the count to settle.
There were 1, 1 and 3 transient differences across the three runs. This
does not identify which descriptor was temporarily open.

The graph watcher also reported failed reads under pressure. See the
[separate match event check](../matches/README.md) for the difference
between querying the graph and receiving an event.
