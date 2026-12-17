# Replay the four-stack colcon benchmark

For the functional composition matrix, use the [PointCloud2 preflight](../composition/README.md) before scheduling timing runs.

## Production qualification

For the publisher-history candidate use the [integrated replay](workload-results/history-19183e3/integrated-6c36e37/README.md).
The historical commands below exercise other configurations. The earlier
[stock-driver comparison](workload-results/history-19183e3/qualification-f174074/README.md)
measured a compatibility path with reclamation disabled. Its guest probes
cannot establish Universe performance with deferred history enabled.

Freeze each arm before launching. Require the expected driver build ID,
source version and capability as well as the hashes and runtime mappings
of the heap hook, agnocastlib, rmw_agnocast, rcl and rclcpp. Require the
same identities on publisher and subscriber. Reject a fallback warning
in a candidate run. Retain failed trials and separate the native reference
from RMW trials. An integrated comparison requires integrated runs of
the workloads being claimed.

## Historical replay

For a comprehensive replay with generic Buffers, [record ownership at each edge](#buffer-ownership-in-comprehensive-replays). The historical runner below predates that comparison.

Run these commands from the **Autoware colcon experiment checkout** on the provisioned laptop, as your normal login user. Pass the separate standalone Git repository as the subject. The runner resolves its HEAD (or the optional last argument) to a commit and builds that source with colcon, Release optimization and one build job. Uncommitted changes to the subject are excluded.

For a quick check, run the 10 Hz loaned Path fixture with native Agnocast + bundled CIE, standalone RMW + standalone CIE, Cyclone DDS and Zenoh. Each arm verifies 60 messages. The standalone reader also verifies the loaded RMW, rclcpp and Agnocast shared library identities.

```bash
bash experiments/rmw-agnocast/standalone/benchmark.sh smoke build/smoke-main ../rmw_agnocast
```

The historical workload matrix uses fixtures compiled for the old PointCloud2 backend. Pin the matching standalone revision and choose a **new** output directory. For the current Buffer layout, run the [RMW contract tests](../../../src/rmw_agnocast/test/README.md).

```bash
bash experiments/rmw-agnocast/standalone/benchmark.sh full build/replay-main ../rmw_agnocast f9a71798315b55eacff4b1673545be3fd594ecb6
```

For a specific revision, append the Git tag or commit after the repository argument. The reference data is the [four-stack baseline](workload-results/final-524ad8a37/README.md), tagged `benchmark/four-stack-colcon-524ad8a37` in the standalone repository.

### Prerequisites and scope

The benchmark uses the local Docker Engine (`default` context). The account running it needs access to that engine and its own systemd user manager. The host provides the Agnocast kernel device. Lyrical and clang run inside the container. The launcher uses the existing local image `local/autoware-migration:awf-buffer-lyrical-zenoh` and read-only mounts from the provisioned Lyrical root for its matching toolchain and ROS libraries. The compiled Universe crop fixtures also link CUDA. The launcher mounts the host CUDA 13 toolkit from `CUDA_HOME` (default `/usr/local/cuda-13.0`) and the host NVIDIA driver libraries read-only. Full mode checks the crop component and both executables in each ROS prefix before building the subject. The standalone cases mount the Cyclone-free prefix directly. Each graph runs in one container with private IPC and loopback networking. The container runs with your UID and GID, a 1,200 MiB build limit or 512 MiB runtime limit, and zero swap. The outer guard still monitors host memory headroom.

To check the prerequisites from the terminal you plan to use, run:

```bash
docker --context default info --format '{{.ServerVersion}}'
export LYRICAL_ROOT="$(cat build/agnocast-lyrical/universe-root)"
BUFFER_BENCHMARK_ENGINE=docker BUFFER_RUNTIME_ONLY=1 experiments/buffer/run-lyrical.sh --stripped bash -ec 'id -u; cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.swap.max; test ! -e /opt/ros/lyrical/lib/librmw_cyclonedds_cpp.so'
```

The check prints your UID, `536870912`, and `0`. If Docker reports a socket permission error, check Docker access for your login account. Running the suite with sudo selects root's user-manager session. The previous bubblewrap backend remains selectable on provisioned hosts with `BUFFER_BENCHMARK_ENGINE=bwrap`. The report records the selected engine because CPU and scheduling conditions can differ.

The laptop needs the released Agnocast device and heap hook, the exported Lyrical root recorded in `build/agnocast-lyrical/universe-root`, the stripped Lyrical prefix, schema catalog under `build/rehearsal-confirm/schema`, and the provisioned Release fixtures and controls described in the baseline report. A full run produced about 3 GiB of raw workload data in the original replay. Allow additional space for the build. Run on an otherwise idle host. The launcher takes an exclusive lock against another invocation and uses the existing per-process memory guards. Cold builds and timed workloads run sequentially. The runner selects the fresh subject packages with read-only mounts inside benchmark processes. Historical fixture installations on disk retain their original contents.

Full mode runs the original 276 timed graph launches, six component churn launches, and separate ownership, stock ROS and API checks. It covers both Path batches, straight and branched crop at 10 and 50 Hz, nominal and double-rate three-LiDAR synchronization, pressure, jitter, overflow, depth, freshness and the sustained tracker/recorder graph with bag readback. The historical sustained fixture uses SQLite for comparability. Native uses bundled CIE, standalone uses standalone CIE where the fixture specifies it, and the individual controls retain their original executor choices.

### Read the results

The historical nominal and double-rate LiDAR cases measure groups 5–24.
Both the native and standalone verifiers receive CPU copies of the final
cloud. These measurements include initial allocation costs and describe
the configured stacks. Compare like receiver policies and time windows
when evaluating steady-state performance. The [sustained comparison](../../buffer/JOURNAL.md#2026-12-12--revisit-native-versus-standalone-on-a-sustained-graph)
uses separate runs for CPU copies and callback-scoped views.

- `provenance.txt` and `binaries.sha256` identify the subject, fixture checkout, host and built libraries.
- `status.tsv` records each stage's exit code. The corresponding `*.stage.log` and workload subdirectory contain the output and per-launch logs. After a build succeeds, full mode continues with independent workloads if an earlier one fails.
- `results/comparison.csv` gives the timed sample count, median and p95 in milliseconds, ratios to native in the same run, and ratios to the same arm in the archived baseline. A blank ratio means no matching reference. For example, the original standalone tracker failed before producing latency samples.
- `results/launches.csv`, `delivery.csv`, `pressure-summary.csv`, `component-churn.csv` and `failures.csv` distinguish timing, delivery and correctness. The pressure and churn files are generated in full mode. A partial pressure report keeps verified launches and lists incomplete inputs in `analyze-pressure.stage.log`; the analysis stage exits nonzero.

A nonzero exit indicates a failed stage, a recorded workload failure or missing/unexpected launch identities. The 1.2× latency milestone is informational. Smoke mode exercises one launch per stack and cannot establish comparative performance.

## Buffer ownership in comprehensive replays

Agnocast can transport a message in shared memory while the subscriber still receives private CPU bytes. Record the publisher API, requested and observed Buffer backend, reader access pattern and executor at each point-cloud edge. Keep the following results separate.

| Run | What to exercise |
| --- | --- |
| Middleware switch | Keep the application's normal publishers and default subscriptions throughout the graph. Add no shared-view helpers or explicit loans. Use this run for claims about migrating unchanged application code. |
| CPU control | Explicitly request CPU bytes in the same fixture used for views. This isolates the effect of changing ownership within that fixture. |
| Shared view | Keep ordinary publication. Accept the `agnocast` backend explicitly or set `acceptable_buffer_backends` to `any`. Check the actual backend and require `agnocast_buffer::try_share` to succeed. Keep the owner alive while reading. |
| View with publisher loans | Keep the view readers and fill publisher loans directly where supported. Check loan counts. Count payload transfers and fallback copies separately before claiming zero-copy publication. |

For the next three-LiDAR and road replays, include the middleware switch and matched CPU and view controls. Check intermediate readers as well as the sink. Keep inputs, algorithms and executor settings fixed across ownership runs. Report unsupported cases and failures separately. Verify frame counts, contents and any recorded MCAP before comparing timings.

Report time to readable bytes and time through a completed private copy separately. Include source preparation time alongside post-stamp latency so that moving work before the timestamp is visible. See the [990eb5c workload audit](workload-results/four-stack-990eb5c/README.md#buffer-ownership-by-workload) for the scope of existing results.
