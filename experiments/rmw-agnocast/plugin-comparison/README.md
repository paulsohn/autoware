# Does the native bridge's generated plugin help a LaserScan route?

Compare one manually created topic route on the laptop. The two native arms run the same probe binary, Agnocast bridge loader, bundled executor and endpoint programs. Only the plugin search path changes. The plugin uses the pub/sub template and helper shipped in the experiment's Agnocast source tree. The generic trial runs the loader's actual fallback. The runner checks the bridge's loaded libraries. The third arm runs the installed Python topic_gateway with ordinary rclcpp endpoints using rmw_agnocast locally and Cyclone DDS on loopback.

## Reproduce

Use the Lyrical experiment worktree with its gateway-index-lookup colcon overlay, exported Lyrical root, packaged heaphook, loaded Agnocast driver and benchmark Docker image. From the worktree root run the following commands, using a fresh output label each time.

```sh
experiments/rmw-agnocast/plugin-comparison/replay.sh repeat1
python3 experiments/rmw-agnocast/plugin-comparison/summarize.py build/plugin-comparison/results repeat1-
```

The native bridge loader is invoked directly, bypassing discovery and route creation time. The gateway type is explicitly named. Both subscribers use reliable QoS. Every process runs on the same laptop, in a fresh network-isolated Docker container per trial. Release builds use Clang 21 and a single build job.

A publisher fills a LaserScan with a sequence number and a pattern in every range, stamps it immediately before the publish path, and sleeps 20 ms after each publish. The reader timestamps callback entry and verifies every sequence number, vector length and element. Latency includes the writer's publication, bridge, network RMW and reader dispatch. Native writers copy the prepared scan into a borrowed loan. Native readers use bundled CIE, while ordinary ROS readers use rclcpp spin. Compare the two native arms to attribute differences to the plugin. Comparing either with the shipped gateway measures the complete alternative path.

Each direction and size has three trials with rotated arm order. The first 12 of 72 delivered scans warm the route. Each trial's reported median averages the middle pair and its p95 uses nearest rank over the remaining 60. Trial-level summary data are in results.csv. The larger scan stresses payload handling. The smaller has 1,080 ranges. These trials measure steady delivery latency at a paced rate. CPU per message, saturated throughput, PointCloud2 buffer handling and a physical network link require separate measurements.

## Export latency breakdown

Run `experiments/rmw-agnocast/plugin-comparison/replay_export.sh` from the same worktree with fresh stage, writer and copy result directories under `build/plugin-comparison/results`. The replay uses the previous colcon overlay's rmw_agnocast source, objects and compiler flags to build the private bulk-copy candidate. It verifies the selected library in the writer's process maps.

The gateway trace is a private copy of the installed script. Its two workers buffer monotonic timestamps in memory and print them at shutdown. The analysis joins the workers by the publisher's timestamp embedded in the little-endian LaserScan CDR header, then matches each scan to the verifier's ordered delivery log. The four successive intervals are writer to raw callback, callback to sender pickup, pickup to completed frame reception, and frame reception to reader callback. Publish duration and socket send duration overlap other intervals and are listed separately. A callback can start on the reader before publish returns.

The writer diagnostic borrows a middleware loan and assigns the prepared scan to it after stamping. The copy candidate keeps ordinary publish and changes only the private writer library's C++ float-array copy loop. Both variants keep source data preparation, gateway and reader fixed. Trials require complete delivery, active subscriber demand and zero overwritten exports.

## Generic C++ export destination

The candidate uses the installed interface type support at route creation. It reads each network-order length prefix, grows a reusable rclcpp serialized message when necessary, reads the payload directly into its buffer, and publishes through a generic network publisher. A separate timer advertises reader demand with the same 50 ms interval and 250 ms disconnect grace as the shipped worker. The experiment redirects explicitly typed export destinations in a private supervisor copy. Both arms use the float-copy writer build. The source, network reader, framing and source overwrite policy are common to both arms.

From the worktree root, first build the float-copy fixture and overlay following the local copy replay. Use fresh output labels for successive runs.

```sh
experiments/rmw-agnocast/plugin-comparison/replay_destination.sh cyclone-repeat1
BENCH_SCAN_NETWORK=rmw_zenoh_cpp experiments/rmw-agnocast/plugin-comparison/replay_destination.sh zenoh-repeat1
experiments/rmw-agnocast/plugin-comparison/replay_destination_checks.sh destination-stage-repeat1
experiments/rmw-agnocast/plugin-comparison/replay_destination_custom.sh custom-repeat1
python3 experiments/rmw-agnocast/plugin-comparison/destination_results.py build/plugin-comparison/results cyclone-repeat1
python3 experiments/rmw-agnocast/plugin-comparison/export_stages.py build/plugin-comparison/results destination-stage destination-stage-repeat1
```

Four alternating A/B pairs per size and backend measure steady-state export. Each reader verifies all 72 scans; statistics exclude the first 12. The Zenoh fixture starts a local router. Separate Cyclone trials join sender and receiver clocks, exercise two successive subscriber lifecycles and check clean EOF, short frames and invalid lengths. A separate custom-message check sends fixed, bounded and unbounded float arrays through each worker and each backend. The C++ worker links only rclcpp and obtains type support from the sourced overlay. Types inferred during discovery and import routes still use the existing worker in this experiment.

## PointCloud2 recording and backpressure

Use the Lyrical overlay and gateway prerequisites above, including the float-copy adoption build. From the experiment worktree run:

```sh
experiments/rmw-agnocast/plugin-comparison/replay_recorder.sh repeat1
python3 experiments/rmw-agnocast/plugin-comparison/recorder_report.py build/plugin-comparison/recorder-results repeat1-
```

The fixture publishes 200 synthetic CPU PointCloud2 messages, each with 32,768 16-byte XYZI points and a known payload. A local application and a stock Cyclone DDS reader timestamp callback entry. Both verify every point word. The separate stock Cyclone recorder runs ros2 bag record with default MCAP storage. The script reopens both closed bags and verifies the topic, dimensions, fields and every payload word before reporting IDs. All components run on one laptop with a monotonic clock, in separate processes. The native comparator uses native application endpoints and bundled CIE; the RMW arms use ordinary rclcpp endpoints.

The writer sleeps 20 ms after each publish. In sequences 0–59 the first recorder runs normally. At 60 the harness suspends its process group for 1.1 seconds and then resumes it. It closes the bag after 139, publishes 140–159 while disconnected, starts a new recorder, and publishes 160–199. The independent network reader remains attached throughout. Reported network latency is arrival at that reader, not persistence time. Only healthy latency statistics discard the first 10 messages. Coverage always includes every message. A second fault condition suspends the gateway destination instead of the recorder, forcing a socket stall. Three trials per arm and condition use one guarded container at a time. Raw logs, bags and exact verified IDs remain under build/plugin-comparison/recorder-results.

The unmodified native generic bridge crashed during the initial PointCloud2 trial. The explicitly labeled native_cpu fixture rebuilds CPU point data in the receiving process with the existing Universe benchmark's cpu_copy helper before serialization. It retains the native bridge's transient-local network publisher; this can replay historical samples to a reconnecting recorder. The queued and inline experimental gateways use volatile network publishers and the same generic C++ destination. The queued source can replace its one pending frame; the inline source performs the socket write in the subscription callback. Socket timing covers the two blocking sends and is diagnostic.

### Nonblocking source handoff

Use the recorder prerequisites above. Run these matrices separately on an idle laptop. Each launch uses the existing memory-limited container runner.

```sh
experiments/rmw-agnocast/plugin-comparison/replay_recorder.sh hybrid-repeat1 hybrid
python3 experiments/rmw-agnocast/plugin-comparison/hybrid_report.py build/plugin-comparison/recorder-results hybrid-repeat1
experiments/rmw-agnocast/plugin-comparison/replay_recorder.sh gather-repeat1 gather
python3 experiments/rmw-agnocast/plugin-comparison/recorder_report.py build/plugin-comparison/recorder-results gather-repeat1-
```

The hybrid source tries one nonblocking scatter/gather socket write from the ROS callback. If the socket accepts only part of the frame, a worker writes the remaining bytes before starting another frame. While the worker owns that frame, the source retains only its latest waiting message. A deterministic split-write check covers a would-block result, each offset inside a four-byte frame header, the header/payload boundary, partial payloads and a complete write. The real gateway experiments use the original frame format and generic C++ network destination.

The first matrix alternates the original queued worker and hybrid in four pairs for each fault condition. The second rotates hybrid, a queued worker that combines header and payload into a single blocking sendmsg, and the adapted native CPU reference for three recorder-pause trials each, followed by a forced destination stall for the combined-write worker. The sender's CPU statistic covers the source process over its endpoint lifetime. Socket times are diagnostic; network callback arrival and reopened-bag contents are the end-to-end checks.

For the stock Zenoh recorder and network reader, run `replay_recorder.sh zenoh-repeat1 zenoh-handoff` from this directory using the worktree-relative script path shown above. This launches a local router for each trial and compares queued and hybrid sources. Use `recorder_report.py` with the result prefix `zenoh-repeat1-`. The adapted native reference was measured only on Cyclone.

### Local callback latency under synchronized LiDAR bursts

From the worktree root, use the recorder prerequisites above and a fresh label.

```sh
experiments/rmw-agnocast/plugin-comparison/replay_burst.sh repeat1
python3 experiments/rmw-agnocast/plugin-comparison/burst_report.py build/plugin-comparison/burst-results repeat1
```

One or three independent writers publish ordinary CPU PointCloud2 messages on separate topics at 10 Hz. In the three-route case, each topic has its own source, destination, local reader, and network reader. A single stock MCAP recorder subscribes to every network topic. All writers fill their payloads ahead of an absolute deadline, share a monotonic start time and stamp immediately before publish. Each cloud contains XYZI fields and a payload pattern identifying its lane and sequence. The fixture reads only generated input; it does not require a sensor or a perception model.

Each backend runs four alternating queued/hybrid pairs for one 2 MiB cloud, three simultaneous 512 KiB clouds, and three simultaneous 2 MiB clouds. A lane sends 60 samples; timing discards its first ten while coverage includes all 60. The reader timestamps callback entry before verifying the point words. The bag verifier reopens the closed MCAP and validates payload, topic, sequence, frame ID, dimensions and fields. A trial reports its worst lane p95 (nearest rank) rather than pooling lanes. Publish-time skew is the spread of header timestamps for each sequence shared by all recorded lanes. These trials exercise healthy recording without intentionally suspending the recorder. The earlier stall trials cover freshness under backpressure.

For a directly comparable adapted-native reference, run `replay_burst_native.sh` with its own fresh label after the main matrix. It alternates native_cpu and hybrid for the three 2 MiB Cyclone routes. The native raw generic bridge has no passing PointCloud2 baseline in this workspace; the native comparator uses the documented reader-local CPU adaptation and native application endpoints. Analyze the new label with `burst_report.py`.

For stage timing on that burst, `replay_burst_trace.sh` selects the existing timestamped C++ destination in a private supervisor copy and runs one queued and one hybrid trial on each network. `burst_trace_report.py RESULTS LABEL` joins the closed-bag header stamp to the network subscriber callback and destination worker clock for each delivered scan after warm-up. The interval from publish return to callback entry is signed because a callback can run before the publish call returns. Timing trials are separate from the uninstrumented comparisons.

The follow-up `replay_burst_cap.sh LABEL` repeats the largest load on both backends. It compares the ordinary hybrid against a private sender that offers at most 256 KiB of payload in its initial nonblocking socket call. A partial frame always finishes on the existing worker. The cap limits the amount of data offered per callback; scheduler delay is still possible. Run four pairs per backend and analyze with `burst_report.py`.

If recorder shutdown fails, keep the trial directory and inspect its recorder log and metadata. When an MCAP was finalized, run `verify_burst.py TRIAL_DIRECTORY LANES POINTS` in the sourced Lyrical environment to recover observed coverage independently. Record the process failure separately. Reopening the bag cannot recover samples dropped from the recorder cache. The harness allows up to 60 seconds for recorder shutdown.

### Laptop pressure and direct Cyclone control

Run `replay_direct.sh LABEL` to compare four alternating direct Cyclone and traced hybrid trials. Both paths have the same three 10 Hz, 2 MiB routes, ordinary network readers, and stock recorder. The direct typed writers use Cyclone with no heaphook or gateway; the gateway arm also has its local Agnocast observers. End-to-end measurements therefore describe each complete path. A host-side monitor samples CPU, I/O and memory pressure-stall totals about every 50 ms. `direct_report.py RESULTS LABEL` interpolates these totals over equal 100 ms windows after the first recorded header stamp in each burst. This system-wide metric cannot identify an individual delayed thread.

Run `replay_receive_buffer.sh LABEL` for three alternating buffer-setting pairs per path, then `direct_trials.py RESULTS LABEL` for the post-warmup event counts, worst-lane p95, UDP counters and CPU throttling. Each fresh Docker network namespace samples Linux UDP counters just before publication and again after a one-second drain. For named reader processes, the harness matches socket inodes to IPv4 socket drop counters. An empty field indicates unavailable attribution. The larger setting requests 8 MiB for the Cyclone UDP receive socket with a process-local CYCLONEDDS_URI. It leaves host kernel settings untouched; reproduction requires adequate kernel receive-buffer limits. `replay_native_buffer.sh LABEL` compares uninstrumented hybrid and the native_cpu adaptation at this same setting. Analyze that last replay with `burst_report.py`.

### What active export costs the local reader

From the colcon worktree root, after preparing the queued and hybrid executables described above, run the following commands. Use a fresh label for each replay.

```sh
experiments/rmw-agnocast/plugin-comparison/replay_local_cost.sh repeat-local-1
python3 experiments/rmw-agnocast/plugin-comparison/local_cost_report.py build/plugin-comparison/burst-results repeat-local-1 build/plugin-comparison
```

Each of eight blocks runs four conditions. Off runs the three local publishers and readers alone. Idle starts the hybrid gateway for each topic with no network subscribers. Queued and hybrid both export to three Cyclone readers and one MCAP recorder. The rotation places every condition in each position twice. The payload is 2 MiB per topic, synchronized at 10 Hz, with the 8 MiB Cyclone receive buffer used in the preceding comparison.

The report checks every local sequence, every active network sequence, source and destination counts, and the absence of demand-driven source subscriptions while idle. The lane CSV includes observed MCAP counts. The pairs CSV compares the slowest local lane's p95 within each trial. Subtracting queued from hybrid holds readers, recording and active routes constant. Subtracting idle from queued includes the entire active export and recording workload.

### Installed gateway export replay

Run from the colcon experiment worktree with the Lyrical Docker and heaphook prerequisites above. The queued reference is the installed gateway from commit `96bb2d171` in the gateway-index-lookup overlay. The replay checks its script hash. Both arms use the same installed float-copy RMW, recorder probe, payload, and network configuration. Use a fresh label.

```sh
d=experiments/rmw-agnocast/plugin-comparison
"$d/replay_installed.sh" repeat-installed build
"$d/replay_installed.sh" repeat-installed qualify
"$d/replay_installed.sh" repeat-installed faults
"$d/replay_installed.sh" repeat-installed burst
python3 "$d/burst_report.py" build/plugin-comparison/burst-results repeat-installed
python3 "$d/recorder_report.py" build/plugin-comparison/recorder-results repeat-installed
```

Qualification verifies the executable selected through the application's ament index with JSON automatic launch. It covers explicit and inferred exports, imports, a generated custom interface, invalid frame lengths, truncated frames and clean end of stream. In the fault trials, the source keeps at most one in-flight and one waiting frame. The destination stall interrupts network delivery for 1.1 seconds. In the rejoin trial the independent network reader exits along with the first recorder, so only the second recorder can rearm export. The shutdown trial keeps the destination stopped while the supervisor and blocked source exit. The supervisor can kill a stopped child after its four-second grace period.

The burst matrix runs four alternating pairs per backend with three synchronized 2 MiB clouds at 10 Hz, a stock recorder and independent readers. The local publisher remains alive while the last scan drains. Compare per-trial worst-lane p95 and inspect coverage for each reader and closed bag. Differences in MCAP coverage and reader delivery are reported independently.
