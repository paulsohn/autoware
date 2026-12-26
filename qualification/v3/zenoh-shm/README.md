# Experiment 0A — Zenoh shared memory on Lyrical

Compare the stock rmw_zenoh_cpp 0.10.6 configuration, the same RMW with Zenoh SHM enabled, and Pilot 5 at 06d80e6. No ROSIDL, application or RMW code changes. This branch uses the existing laptop qualification fixture. It does not install packages into the pilot.

## Configuration and verification

The only Zenoh override on the measured SHM arm is

```bash
export ZENOH_CONFIG_OVERRIDE='transport/shared_memory/enabled=true'
```

Apply this in the router and both endpoint environments. Use the installed 512-byte threshold, lazy initialization and 48 MiB pool. The shared-memory size and locked-memory allowance are separate limits. All measured containers get a 1 GiB /dev/shm and 4 GiB RAM with no additional swap. The locked-memory limit per process is 128 MiB for the one-hop tests and 512 MiB for the road graph, identical across arms within each comparison. The machine stays on AC with its display on, swap off, one container at a time. Keep the extended 3.0.0 driver loaded for the Pilot 5 runs.

[trace.c](trace/trace.c) inspects the Zenoh C API at two boundaries. Just before ze_advanced_publisher_put, ask whether the outgoing bytes are backed by SHM. At z_sample_payload in another process, ask the same question again and check the payload length. An ordinary outgoing buffer and SHM-backed incoming buffer indicate transport promotion. Both backed indicates the RMW already supplied SHM to Zenoh. Neither result implies a loaned C++ ROS message. The C API logs a conversion error when the diagnostic asks about ordinary bytes. This is expected for negative controls. An SHM provider allocation error is a separate failure.

The diagnostic library only runs in evidence passes. Timed launches have no trace library. Loopback byte counts span a complete launch in one isolated container network namespace and include discovery, unrelated control traffic and warmup. They provide an independent check for gross fallback. They cannot classify individual samples.

## Repeating on the qualification machine

Use the frozen fixture from 06d80e6 with its original manifests, graph applications and Docker image. Its absolute road and Lyrical prefixes must remain present. Set OUT to a fresh directory in this checkout. Use the normal login with Docker access. The C diagnostic is built through colcon.

```bash
export FIXTURE=$HOME/workspace/rmw-agnocast-v3/build/bench-06d80e6
export OUT=$PWD/build/repeat-0a
export STUDY=$PWD/qualification/v3/zenoh-shm
mkdir -p "$OUT"
bash "$FIXTURE/run" verify
bash "$STUDY/container" build build "$OUT"
bash "$STUDY/replay" smoke
cd "$OUT"
python3 -B "$STUDY/proof.py"
systemd-inhibit --what=sleep:idle bash "$STUDY/replay" measure
python3 -B "$STUDY/results.py"
bash "$STUDY/steady"
systemd-inhibit --what=sleep:idle bash "$STUDY/road" smoke
systemd-inhibit --what=sleep:idle bash "$STUDY/road" measure
```

Use a quiet machine for measurements. A STOP file under OUT stops the next block. Preserve failed evidence before restarting. Do not run the full pilot benchmark or soak concurrently.

[Payload](payload.py) reuses the pilot's one-hop C++ programs, QoS, executor, retained previous message check and address checks. All use standalone CIE. Zenoh uses normal CPU fields with no external Buffer backend. Pilot 5 runs both the ordinary Image subscription and the explicit Agnocast view. The latter is marked imageView. Its paired reference is ordinary Zenoh Image. Every order of the three stacks runs once. Discard ten warmups per 60-frame launch. Compute each launch's median and inclusive p95, then the median of each statistic over six rounds. Ratios use matched rounds. A ratio below one favors the numerator. Delivery begins just before publish and ends at callback entry. Total includes construction and filling. CPU seconds include publisher and subscriber startup and shutdown, excluding the separate Zenoh router.

[Road](road.py) reuses the Buffer-aware crop and three-LiDAR synchronizer, matched replay nodes, recording and readback. Rotate each stack through each position once per grid. Reverse each order for the other grid. Time 120 groups per launch. Report first readable handoff, private copy completion and downstream tracker separately. Whole-graph CPU includes the router. Treat three rounds per grid as a focused comparison.

## Verification findings

The first attempt used Docker's default 8 MiB locked-memory limit and 1 GiB of /dev/shm. The workload delivered its messages but logged 10 lazy provider creation failures with OS error 12. None of 120 above-threshold receives had SHM backing. With 128 MiB, 103 of 120 received SHM. Forcing initialization with the additional override `transport/shared_memory/mode="init"` gave 106 of 120. Neither mode guaranteed the very first frame. The scalar and IMU messages were below the configured threshold. See [startup samples](startup-proof.csv).

A publisher can successfully allocate SHM and still deliver through loopback. In one instrumented Path launch at 50 Hz, all 50 post-warmup publications were SHM-backed but none arrived that way. Loopback carried 4.73 MB, comparable to the default control. Preserve the [first diagnostic](audit-one-steady.csv) independently of the [second diagnostic](audit-shm-steady.csv). For timed runs, the launch-level traffic guard requires fewer than 30% of the nominal serialized bytes on loopback for every above-threshold SHM launch. Every corresponding default launch must send at least the full nominal amount. This is a proxy for transport use, not an exact count of shared samples.

The road fixture revealed another limit. At 128 MiB it delivered just one of 20 groups twice with the diagnostic and once without. Repeating with `RUST_LOG=warn,zenoh_transport=debug,zenoh_shm=debug` showed 58 errors opening POSIX SHM in the crop container. It processed two of 60 input clouds. Changing only the Docker memlock limit to 512 MiB in the uninstrumented control recovered all 20 groups. A process importing other publishers' mappings needs room beyond its own pool. These are observed working values for this topology, not minimum requirements. No extra scheduling privileges were granted. Zenoh warned that its watchdog threads could not raise their priority.

To repeat the limit controls in fresh output directories, change the `--ulimit memlock` argument of the study's container launcher for the payload or the generated road container command for the graph. The road scripts require a working smoke check before measurement. Use the log and stage counts when a run fails. Inspect [PointCloud2 evidence](cloud-proof.csv) for both Zenoh arms. The raw, cropped, synchronized and relayed clouds used ordinary outbound buffers. Zenoh promoted 155 of 160 receptions to SHM. This is separate from the Pilot 5 application-level view checks.

### Failed attempt retained

The first SHM attempt in payload round 6 stopped near startup of the 4 MiB, 50 Hz Image case. Its generic application assertion combines payload, order and readiness checks. The trace was off. The cause is unknown. Discard the partial block and repeat the whole SHM arm with `bash "$STUDY/replay" retry6` after moving the failed directory aside. All 14 launches then passed. This replacement happened at the end of the round. The timing summaries describe successful runs, not a loss rate.

The optional `bash "$STUDY/startup"` builds only a diagnostic Image test through colcon with assertion line and out-of-order stamp logging. It starts fresh endpoints 40 times per Zenoh configuration and tests the first 12 frames at 50 Hz. Both sets passed. The short checks do not rule out an intermittent issue during a longer run.

After smoke checks and measurement run `python3 -B "$STUDY/evidence.py"` in OUT. The two optional controls under initial/0-shm and eager/0-shm are included if present. To retain multiple full diagnostics, rename audit-shm and audit-harness before running steady again. Reprocess an archived directory with `python3 -B "$STUDY/steady.py" audit-one`.

## Comprehensive Pilot 5 matrix

The frozen host campaign at 06d80e6 uses separate `zenoh` and `zenoh_shm` rows. They select the same rmw_zenoh_cpp and use the same ROS messages, applications, executor and QoS within a comparison. The default leaves the override unset. The SHM row sets the following for the whole Zenoh side, including its router.

```bash
export ZENOH_CONFIG_OVERRIDE='transport/shared_memory/enabled=true;transport/shared_memory/transport_optimization/pool_size=16777216'
```

The matrix uses **16 MiB** throughout. The earlier focused 0A results above used 48 MiB. Keep the two datasets separate. A large first-publication delay with 48 MiB disrupted the three-LiDAR synchronizer. Both matrix rows have the same locked-memory budget of 128 MiB per process for payloads and 512 MiB for graphs and recording. Zenoh still deserializes at the ROS boundary. A SHM-backed transport sample does not imply identity of the ROS object.

The seven payload configurations include Pilot 5 with CIE and EventsCBG, coupled and split native Agnocast, Cyclone DDS and both Zenoh settings. Only Pilot 5 has the explicit Agnocast Image view cases. Native data paths use the Agnocast client API. The graph suite keeps both Zenoh controls on every comparable topology. Pure intra-process legs exercise rclcpp IPC. In grouped composition, the mixed recorder leg crosses a process boundary. In recording trials, the local application stays on rmw_agnocast and only the gateway export and recorder change network RMW. The storage comparison and KVM soak are independent.

### Preparing another copy

The current laptop fixture already contains the update. To upgrade another verified, unmeasured copy of the original 06d80e6 campaign, first set FIXTURE, OUT and STUDY as above and build the diagnostic with colcon. The installer archives the old scripts and smoke checks in before-zenoh-shm. Keep that directory to replay the original 0A study. The patch targets the machine-specific launcher files in the fixture, outside Pilot 5 source. It does not rebuild the binaries or change guest.inputs.

```bash
bash "$STUDY/install-matrix"
systemd-inhibit --what=sleep:idle bash "$STUDY/smoke-matrix"
cd "$FIXTURE"
bash run verify
bash run status
```

Reserve a quiet window before starting `bash run benchmark`. Six rounds cover 612 payload launches, 30 recording trials, 672 graph blocks and 18 storage blocks. The summary compares paired rounds against each Zenoh control independently. Keep failed attempts separate. Start endurance separately with `bash run soak` only after deciding to freeze the revision.

### Evidence and limits

The short payload checks trace the subscriber boundary. For each payload at or above 512 bytes, require the last six of twelve SHM-mode receptions to be SHM-backed with the correct length. Require ordinary storage throughout for the default and the below-threshold cases. The timed launches run without tracing. Check loopback bytes against the traced message size times the frame count. Apply the same check to the recorder using its 1 MiB image size. For above-threshold traffic the default must carry at least the nominal bytes and the SHM setting must carry less than 30%.

For graphs, compare isolated loopback traffic with the matched default launch. Require less than 30% for SHM. For six-frame cloud checks only, allow less than 50% to accommodate startup. A missing default or an excessive ratio quarantines the candidate as unverified.json. The graph traffic check covers the complete launch. It cannot identify fallback on an individual edge or classify IPC deliveries. Inspect loopback_bytes in the reports alongside latency and CPU time.
