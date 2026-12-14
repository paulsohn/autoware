# Standalone point-cloud crop workload

Run the publisher, production crop component and subscriber as three native
processes on a host with the matching Agnocast driver. Select a new CSV path on
each run.

```bash
bazel run --config=runtime --config=linux-x86_64 --config=standalone-rmw --config=expensive \
  //bazel/tests/scoped_pointcloud_loans:standalone_crop_case -- /tmp/standalone-crop-01.csv
```

The publisher sends 60 frames of 32,768 points at 10 Hz. The subscriber
requests the Agnocast Buffer backend and checks every surviving point and its
order. The CSV contains frame number and latency in nanoseconds. The adjacent
JSON records group CPU usage, peak child RSS and drops. Exclude the first ten
frames for steady-state latency. The [earlier measurements](results/2026-12-10/README.md)
use the same crop workload with three retired implementations.

[Standalone RMW results and comparison](results/2026-12-14/README.md).
