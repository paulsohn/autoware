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

## 1. Automatic CPU views with the hybrid publisher

Use an empty OUT directory. The prepare step reconstructs the archived fixtures at f289183 from the sibling Pilot 5 build. It expects cpu-ownership, crop-ownership, first-ownership and crop-loop/once. It overlays the frozen transport, rcl, rclcpp, and generated companions. The latter exclude dynamic byte fields. The explicit arm uses the stock pilot RMW. Each modified RMW is built against its matching Buffer headers. Borrowing applies to the LiDAR processes only. Unmodified processes load the frozen pilot. The audit uses the tree-sitter versions documented in f289183 and its cv_bridge adaptation.

```bash
export OUT="$HOME/workspace/rmw-agnocast-lab/build/lab/hybrid"
mkdir -p "$OUT"
bash hybrid prepare
bash hybrid build
bash hybrid audit
bash hybrid measure
python3 roads.py
```

The three modified variants passed sanitizer ownership checks and typed and serialized cross-process checks on Pilot 5 and Cyclone. For each variant all 12 Image and PointCloud2 CDR hashes matched, from zero to 4 MiB. Stock codecs in the same process still decoded an empty 4 MiB Image. The negative test caught this. There is no automatic runtime ABI rejection. See abi-checks.txt. The YabLoc-style BGR overlay still changed peer bytes through an OpenCV alias. Copying the output first kept both inputs unchanged. Taking a writable iterator could detach and invalidate a prior reader. The selected audit paths still require explicit migration.

Five rotations of both grids, reversing order across grids, validated all 50 road jobs. Each job checked 120 groups and MCAP readback. Both crop and synchronizer verified 360 shared inputs in each borrowing arm or 360 private copies in the private arm. All treatments used a single writable output lookup per cloud. The private control uses the first build with borrowing disabled. CPU uses a borrowed vector, span retains vector compatibility, and first requires the explicit read and write API.

Times below are medians of per-job p50/p95 in milliseconds. The first two columns of times measure the LiDAR handoff. CPU is seconds per job.

| Grid | Arm | Readable | Private complete | Cloud | Tracker | CPU |
|---|---|---|---|---|---|---|
| fine | explicit | 2.223/6.327 | 2.314/7.136 | 5.442/9.864 | 51.380/55.949 | 11.598 |
| fine | private | 4.204/7.648 | 4.293/8.614 | 7.226/11.499 | 52.782/57.299 | 11.819 |
| fine | cpu | 2.299/6.184 | 2.378/7.166 | 5.506/9.812 | 51.195/56.062 | 11.656 |
| fine | span | 2.273/6.106 | 2.357/6.343 | 5.462/10.130 | 51.343/55.876 | 11.577 |
| fine | first | 2.250/6.292 | 2.346/7.292 | 5.411/10.277 | 51.228/55.692 | 11.564 |
| coarse | explicit | 2.836/7.511 | 2.947/7.753 | 6.919/12.545 | 26.461/32.025 | 8.877 |
| coarse | private | 5.422/10.049 | 5.523/11.102 | 9.141/14.946 | 28.324/34.600 | 9.046 |
| coarse | cpu | 2.875/7.708 | 2.969/8.043 | 6.917/12.977 | 26.612/32.383 | 8.834 |
| coarse | span | 2.822/7.561 | 2.914/7.810 | 6.889/12.806 | 26.435/32.266 | 8.836 |
| coarse | first | 2.782/7.528 | 2.888/7.798 | 6.793/12.876 | 26.390/32.630 | 8.888 |

Sharing matters at the handoff. No one shared representation consistently improves both percentiles over explicit Pilot 5 views. Keep the latter for the pilot. The other experiments use first as a way to express ownership across providers.
