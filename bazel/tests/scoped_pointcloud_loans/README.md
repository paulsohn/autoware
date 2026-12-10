# Scoped PointCloud2 loan fixture

This opt-in experiment is tracked in [Phase 9.23](../../../docs/bazel/PLAN.md#phase-923-scoped-loans).
Its build, lifetime, cold-start and paired-measurement gates pass;
[results](results/2026-12-10/README.md) retain the observed variation.

The source protocol is pinned to
[paulsohn/autoware at e1699e0e](https://github.com/paulsohn/autoware/tree/e1699e0e4c7654c01f6dcfa8436851e3d63aa295).
The original `src/rmw_agnocast` files live in this checkout's
`src/core/rmw_agnocast`; its provenance file records the exact origin.
The endpoint, loadable probe and fixed-wait runner here come from that revision's
`universe_crop_benchmark` and `agnocast_rmw_loan_probe`. The loadable probe uses
the module's public header path rather than a sibling checkout path.

The repository rule copies the current wrapper headers and point-cloud
preprocessor headers/two implementation files before applying experiment
patches. It does not patch their source repositories. The crop adaptation uses
receiver-local spans for all point reads and scopes the first output resize.
The CPU-only buffer adapter deliberately excludes the earlier CUDA/shmem matrix.
Validation also reads through this adapter: native CPU Buffer::size() would
dispatch through a foreign process's backend vtable. The adapted native path
uses the shared CPU vector directly; scoped readers use a receiver-local view.
The crop algorithm, source node defaults and ordinary wrapper remain unchanged.
Native endpoints select the single-threaded executor and crop selects the
callback-isolated executor, matching the pinned protocol.

The initial `loan_contract_test` runs the pinned flat/nested message loan/copy
cases, CPU cloud copy/view/publisher-loan cases and retained pressure/restart
case. Each child gets the declared heap hook and isolated synchronization files.
The Python test process itself is not preloaded. Missing kernel/device support
fails the gate. This is a scoped transport experiment; the manual bridge,
deliberately killed-reader contract and general RMW conformance are separate
from its acceptance scope.

Use `--config=scoped-loans --config=runtime --config=expensive
--config=linux-x86_64`. The profile preserves Cyclone interface generation,
selects the standard dynamic RMW loader, and supplies Cyclone's runtime
libraries and typesupport discovery resources. The custom RMW is explicit test data; selecting it is a child
runtime decision. Without this profile, experiment consumers are incompatible.
Ordinary components continue to use their original public dependency labels.

## Run the gates

Use a native Linux x86_64 worker with the matching Agnocast 2.4.1 kernel module
loaded and `/dev/agnocast` readable/writable. The declared heap hook is built by
Bazel. Check the device from the same host execution environment as the tests;
these targets deliberately fail rather than skip a missing runtime prerequisite.
Keep heavy builds/tests sequential and use the machine's ignored resource limits.

```bash
bazel test --config=runtime --config=scoped-loans --config=expensive \
  --config=linux-x86_64 --config=no-agnocast \
  --jobs=1 --local_test_jobs=1 --nocache_test_results --test_tag_filters=-manual \
  --test_env=LD_LIBRARY_PATH=lib \
  --test_env=RMW_IMPLEMENTATION=rmw_cyclonedds_cpp --test_env=ROS_DOMAIN_ID=90 \
  @rclcpp//test:all @rmw_implementation//test:test_functions \
  //bazel/tests/scoped_pointcloud_loans:loan_contract_test \
  //bazel/tests/scoped_pointcloud_loans:pipeline_test \
  //bazel/tests/autoware_agnocast_wrapper:constructor_shutdown_test
```

The rclcpp selection has 110 functional runners; seven manual performance targets
are identified separately. Existing source/backend guards remain unchanged.
The original RMW functional target has four cases. Repeat that target with
`--test_env=RMW_IMPLEMENTATION=` to qualify indexed backend fallback.
`loan_contract_test` covers all three ownership groups. `pipeline_test` checks
a cold Cyclone diagnostic observer plus native/scoped crop payloads; each group
must preserve all 60 frames, required loan/copy/wait counts and clean shutdown.
The generated-main companion checks ten native/ROS child profiles.

## Paired measurements

```bash
bazel run --config=runtime --config=scoped-loans --config=expensive \
  --config=linux-x86_64 //bazel/tests/scoped_pointcloud_loans:benchmark -- \
  --output /tmp/scoped-pointcloud-results
```

Use a fresh output directory. The benchmark executes six rotated forward/reverse
orders, three modes per order, each in a fresh process group. It saves the raw
60-frame CSV, role logs and child-resource JSON per group plus `summary.json`.
Only frames 10–59 contribute latency statistics; p95 uses nearest rank, matching
the pinned protocol. All 60 frames still contribute correctness and resource
checks. Child CPU includes startup/teardown; peak RSS is the largest individual
child, not aggregate simultaneous memory. Scoped writers must each report 60
loans and zero private payload copies; the longer-loan control expects 59/zero
after one ordinary warmup publication.

Compare pooled and per-order results, including paired spread. The 1.20× native
median/p95 threshold is a pooled engineering milestone. Passing it does not
establish a stable performance advantage or select an application default.
See the [journal](../../../docs/bazel/JOURNAL.md#phase-923-scoped-loans) for
module prerequisites, diagnosed failures and complete acceptance evidence.
