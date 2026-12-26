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

## 2. Lifetime and shared memory without Agnocast

The remaining exchange probes send the byte fields of a 4 MiB Image and a 1 MiB PointCloud2. They do not implement a new RMW. A Unix socket coordinates independent reader and writer processes, with one outstanding send plus a retained previous sample. This limits queuing. The socket is also a notification for iceoryx2 and Zenoh. The probes omit ROS discovery, executor dispatch and normal message metadata. The costs are useful for comparing storage designs, not as end-to-end ROS timings.

Set OUT to a fresh directory per mode. For example, run the following from this directory, repeating with provider, explicit and paced. The wrapper mounts the archived span headers, the first build's CDR codec for the pool fallback, and the existing shmem_buffer installation from autoware-buffer-clean. The recorded provider library SHA-256 was 0780040d11fd41f68cb8bfd270bd60af1894b317475671c8abbda66861e99d6a.

```bash
export OUT="$HOME/workspace/rmw-agnocast-lab/build/lab/pool"
mkdir -p "$OUT"
bash run pool > "$OUT/pool.csv"
python3 collect.py pool
```

Each row summarizes six launches with ten warmup and fifty timed frames per launch. Measurements are microseconds, p50/p95. Prep includes filling bytes. Ready runs from end of fill to receipt of the first readable span. Copy runs from the same starting point through copying into a preallocated private vector. Total includes preparation through ready. CPU counters include the later whole-payload checks. The warmups check shared mapping device, inode and offset between processes. Every frame checks the pointer returned by the Buffer or read handle and both current and retained content. The last view survives writer exit. The CSV includes cold delivery, observed alignment capped at 64, resource counts, and resident memory. Reader peak RSS can include library code and shared pages.

| Mode | Prep | Ready | Copy | Total | Writer minor faults | Reader peak MiB |
|---|---|---|---|---|---|---|
| pool-cloud | 11.86/15.02 | 4.79/6.39 | 20.84/23.97 | 16.72/19.83 | 0 | 23.7 |
| pool-image | 46.81/50.88 | 8.10/8.81 | 80.28/87.22 | 55.03/60.45 | 0 | 35.6 |
| explicit-cloud | 553.44/743.27 | 41.21/66.55 | 85.22/116.32 | 596.31/786.17 | 12081 | 63.4 |
| explicit-image | 156.88/2541.57 | 10.91/93.86 | 110.17/399.07 | 168.06/2616.30 | 20501 | 129.3 |
| provider-cloud | 548.85/687.01 | 40.59/51.03 | 84.51/97.35 | 590.25/728.44 | 11952 | 62.9 |
| provider-image | 162.39/2454.05 | 10.18/87.02 | 113.66/375.71 | 171.50/2528.28 | 20501 | 129.4 |
| paced-cloud | 52.32/64.19 | 62.91/70.60 | 104.06/120.89 | 115.18/132.91 | 0 | 8.9 |
| paced-image | 128.25/159.03 | 59.19/69.77 | 218.63/254.10 | 190.44/216.25 | 0 | 21.0 |

The three-slot memfd pool reserves a reference per queued reader before notification. A separate two-reader process test delays one take until the other exits. Pressure, stale generations, last-release recycling and explicit writes after retention pass. Under a full pool, an additional functional test sends a complete serialized 64 KiB Image and PointCloud2, then verifies private reconstruction after publisher exit. Direct Cyclone serialization of the borrowed experimental Image terminated the test writer with signal 11. Explicitly materializing the CPU vector first passed. This is a mixed-dependency configuration. The failure does not establish which generated component must change. Reject automatic deployment. The probe does not reclaim a lease after an unannounced reader crash or implement late joining.

The provider and explicit arms both use the existing shmem_buffer pool, its FD broker, import cache and generation checks. The former pins an imported reader behind a CPU span. The latter uses stock ShmemBufferImpl and a read handle. Neither arm loads a ROS transport plugin. The writer holds the block until the receiver acknowledges acquisition. Merely queuing a descriptor would leave a race with reuse or shutdown before the first import.

The provider enforces a 100 ms reuse grace period. Burst traffic showed steep fault and memory costs with either API. A 55 ms delay between sends allowed two alternating buffers to age, bringing the median timed publisher fault count to zero. The paced check also delayed one take 150 ms. Pacing changes scheduling and cache temperature too. Do not interpret it as an isolated estimate of the grace period cost. Prefer explicit queue leases and a bounded pool over relying on elapsed time.

## 3. iceoryx2 versus its ROS adapter

Use the adapter's own pinned provider. The small Lyrical patch makes the service response argument match the installed mutable signature and records Cargo's resolution of the adjacent path dependency. It changes no pub/sub code. The provider and adapter were built offline in the container through colcon. This is separate from the earlier classic iceoryx PSMX experiment.

```bash
export ICEORYX=/tmp/p5iox
export ADAPTER=/tmp/p5adapter
export CARGO_HOME=/tmp/p5cargo
export PATH="$HOME/.rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin:$PATH"
export OUT="$HOME/workspace/rmw-agnocast-lab/build/lab/iox"
mkdir -p "$OUT"
git clone https://github.com/eclipse-iceoryx/iceoryx2.git "$ICEORYX"
git -C "$ICEORYX" checkout 600b2d80c2d44e3a7d938e15689a7e222ca6ac8d
git clone https://github.com/ekxide/rmw_iceoryx2.git "$ADAPTER"
git -C "$ADAPTER" checkout d729532a6803f8169f8bcf26aa4f72a76f7124be
git -C "$ADAPTER" apply --unidiff-zero "$PWD/lyrical.patch"
ln -s "$ICEORYX" /tmp/iceoryx2
cargo fetch --locked --manifest-path "$ICEORYX/Cargo.toml"
cargo fetch --locked --manifest-path "$ADAPTER/rmw_iceoryx2_interoperability/Cargo.toml"
bash run iox-build
bash run iox > "$OUT/iox.csv"
bash run iox-adapter > "$OUT/iox-adapter.csv"
python3 collect.py iox
python3 collect.py iox-adapter
```

Cargo 1.99.0 was used. The host relative path for interoperability must resolve to a sibling named iceoryx2. Fetch all locked targets because binding generation reads Cargo metadata. The container mounts the same checkout at /iceoryx2.

| Native slice | Prep | Ready | Copy | Total | Writer minor faults | Reader peak MiB |
|---|---|---|---|---|---|---|
| iox-cloud | 12.45/15.37 | 5.41/7.95 | 21.61/26.98 | 17.86/22.51 | 0 | 12.4 |
| iox-image | 49.69/58.16 | 8.93/11.75 | 82.00/94.18 | 57.89/69.56 | 0 | 24.2 |

| Adapter | Publish to typed take, µs | Reader minor faults |
|---|---|---|
| iox-adapter-cloud | 94.56/849.47 | 391.0 |
| iox-adapter-image | 403.04/3494.18 | 1495.5 |

All twelve adapter invocations reported loan support for Int64 and none for the dynamic type. The adapter's rmw_publish uses serialized size and serialization into a byte loan in that case. A manual rclcpp take rebuilt an ordinary typed message and checked every byte. The probe omits the executor and times from before publish through take including side-channel notification. It cannot predict full ROS graph performance. The adapter also warned that several event handlers are unsupported.

The native C++ probe filled an uninitialized loaned slice and retained the received sample behind the CPU Buffer. The shared byte field worked without process-global allocation routing. Generalizing that to existing nested ROS messages requires another representation or a serializer. A raw slice does not preserve a vector of strings.

## 4. Zenoh native payload

```bash
export OUT="$HOME/workspace/rmw-agnocast-lab/build/lab/zen"
mkdir -p "$OUT"
bash run zen > "$OUT/zen.csv"
python3 collect.py zen
```

Two peers connect over loopback. The publisher fills a POSIX SHM allocation and moves it into Zenoh bytes in both arms. SHM negotiation alternates on and off, reversing order each round. The receiver clones the Zenoh byte owner and requires z_bytes_as_loaned_shm on every SHM sample. The TCP control requires the opposite and materializes one vector before exposing a span. The subsequent timed copy is an extra consumer action. The wrapper sets a 128 MiB container memlock limit because creating the 32 MiB provider failed at the default limit.

| Mode | Prep | Ready | Copy | Total | Writer minor faults | Reader peak MiB |
|---|---|---|---|---|---|---|
| zen-shm-cloud | 25.35/37.27 | 44.35/78.25 | 68.31/105.07 | 72.26/112.91 | 0 | 49.0 |
| zen-shm-image | 113.66/136.75 | 122.33/136.12 | 248.96/268.44 | 236.00/261.94 | 0 | 55.0 |
| zen-tcp-cloud | 33.67/45.89 | 316.57/360.16 | 339.20/379.79 | 352.15/393.05 | 1 | 16.8 |
| zen-tcp-image | 150.96/165.69 | 1205.22/1463.56 | 1314.74/1577.76 | 1363.47/1632.64 | 0 | 32.9 |

Native shared bytes avoided the private receive conversion. This is a new application contract. The rmw_zenoh_cpp reference in the full matrix already uses SHM when requested, but takes a standard typed ROS message. It also uses different scheduling, pacing and routing. Do not attribute the whole difference to a particular serialization function or extrapolate raw transport numbers to an executor. Use the actual returned alignment for any element type wider than a byte.

## 5. Generated relative offsets for nested messages

```bash
export OUT="$HOME/workspace/rmw-agnocast-lab/build/lab/layout"
mkdir -p "$OUT"
bash run layout > "$OUT/layout.csv"
python3 collect.py layout
```

The build parses the installed Path and DiagnosticArray IDLs and their dependencies. It generates records, packing and reconstruction functions for the field types encountered. Strings and nested sequences use 32-bit offsets and lengths. A checked span accessor interprets each range relative to a retained, read-only mapping. The receiving process maps the same file at a different address. It checks field extents, alignment, empty values, a retained previous sample, and access to the final view after writer exit. Releasing the final view must release the mapping.

The direct builders and example traversals are hand-written application code. The Path contains 512 poses with mixed empty and long labels. The DiagnosticArray contains 128 statuses with zero to four key/value pairs each. Ten warmups per launch validate full typed equality and CDR round trips. Each timed sample checks ordering and the previous traversal. Empty roots run separately. Times are medians of six per-process p50/p95 statistics, 100 measured frames each, in µs.

| Source | Block bytes | Input bytes copied | Build | Delivery to root | Traverse | Materialize | Serialize |
|---|---|---|---|---|---|---|---|
| diagnostics-direct | 31330 | 3423 | 4.08/4.17 | 3.42/3.95 | 0.54/0.56 | 12.68/13.22 | 55.73/60.56 |
| diagnostics-pack | 31330 | 22609 | 5.94/6.13 | 3.83/4.21 | 0.55/0.58 | 12.66/13.23 | 55.70/60.64 |
| path-direct | 71928 | 0 | 3.68/3.78 | 3.70/4.05 | 1.60/1.62 | 9.34/9.90 | 136.93/144.14 |
| path-pack | 71928 | 67816 | 7.11/7.24 | 3.88/4.21 | 1.60/1.61 | 9.33/9.99 | 135.12/142.96 |

Pack starts with an existing message and excludes generating it. Direct builds the final block in place. The byte count records scalar and string content copied by the packing functions. It excludes initialization, metadata and direct production of values. Direct construction still writes the payload. Diagnostics copies constant keys and names. The traversal reads selected fields from each entry. Materialization reconstructs every field, and serialization is measured afterward on that ordinary message. These are sequential operations, not interchangeable full-message reads.

This prototype assumes a trusted local writer with the same compiled layout, byte order and alignment rules. The two-slot protocol bounds retention to one preceding message. The shared owner pins the mapping but does not reserve a slot indefinitely. A practical implementation would couple ownership to a queue lease and define schema identity and a fallback for unsupported fields. This is a separate design from Pilot 5's generated inspection of standard C++ objects.

## Decision

Keep 06d80e6 as the pilot candidate. Enabling borrowed bytes automatically removed application configuration, with no consistent gain over the explicit view. The mixed serializer failures and the shallow OpenCV input write remain migration blockers. The most promising follow-up is a generated immutable message view with a reservation that outlives the queue. The iceoryx2 slice is a useful independent storage control. None of the raw probes establishes a production replacement for ROS middleware.
