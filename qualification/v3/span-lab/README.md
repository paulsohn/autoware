# Ownership experiments on 06d80e6

All work here is parked. The Pilot 5 code is unchanged. See [the frozen campaign](../campaign-06d80e6/README.md) for the standard ROS measurements. The experiments reuse the same Lyrical root, Docker image, split workspace, heaphook and extended 3.0.0 driver. Only the allocator and hybrid trials require Agnocast. The isolated data exchange trials can run without loading its hook or exposing its device.

Run from this directory with the frozen campaign and the archived Buffer fixtures available. Give each probe a separate output directory. The wrappers limit colcon to a single build job, use Release, and sample host memory in the output directory.

```bash
export FIXTURE="$HOME/workspace/rmw-agnocast-v3/build/bench-06d80e6"
export OUT="$HOME/workspace/rmw-agnocast-lab/build/lab/alloc"
bash run alloc > alloc.csv
```

## 0C. Allocator and initialization

Six rotated blocks used 10 warmups and 100 measured fills per process. The byte vector was 4 MiB. Path contained 512 poses with 80-byte frame IDs. During warmup the probe checked both vector and string storage against the local pool range. The hook-only arm kept routing disabled. The shared arm enabled the allocation scope. The loan arm borrowed actual publisher storage and cancelled it after filling. No subscriber participated. Retention tuning affects only the separate glibc control. Reuse keeps a fully sized private message.

Times are microseconds. Ready ends after fill. Release includes destruction or cancellation. Reuse keeps its storage alive. CPU and minor faults cover the loop. RSS columns are process values in KiB including the resident pool and other mappings, not allocated message bytes.

| Mode | 4 MiB ready p50/p95 | Path ready p50/p95 | Path through release p50 |
|---|---|---|---|
| Private | 59.24/64.31 | 5.92/5.98 | 10.10 |
| Private with glibc retention | 59.52/65.36 | 5.79/6.30 | 9.90 |
| Reuse | 29.48/31.05 | 0.76/0.79 | 0.78 |
| Hook private | 59.58/64.40 | 6.56/6.60 | 11.07 |
| Shared scope | 60.18/64.69 | 7.10/7.17 | 10.63 |
| Loan | 59.90/64.63 | 7.31/7.82 | 10.92 |

The first build suggested an extra 30 µs on a loan. Making resize initialization observable before fill removed that gap. The table uses this controlled build and barrier=1 for bytes. The runtime switch also changed code generation for barrier=0, so it cannot identify the exact eliminated stores in the original binary. Reusing a full vector saves a fill. In this warm single-publisher context the allocator difference on Path is too small to explain the tens of microseconds of delivery overhead. Retain the default allocator settings for the primary comparison.
