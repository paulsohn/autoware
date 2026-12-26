# Pilot 5 on Agnocast 3.0.0

## Primary road benchmark

Use the [Buffer-aware road replay](road/README.md) for Pilot 5 performance
comparisons. It exercises explicit read-only views at both crop and
synchronization. Keep ordinary ROS delivery in compatibility testing.
The archived comprehensive results describe their original configurations.

## Baseline

The reference is the unmodified AWF tag 3.0.0, commit
`cf62796f7b4953001584307b28033b1d982bccff`. Use its source tree for
the baseline. Keep all pilot packages out of this control build. Keep independent install prefixes
for the original client, extracted client and RMW. Neither a successful
compile nor the 2.x timing data qualify a new configuration.

Start with an empty workspace. Set AWF to the Agnocast git repository
and HERE to this directory. Export the pinned source, including the
shared ABI header installed by agnocast_ioctl_wrapper.

```bash
git -C "$AWF" archive cf62796f7b4953001584307b28033b1d982bccff src | tar -xf -
cp -r "$HERE/lifetime" .
cp "$HERE/native-build" .
```

Mount this workspace at /ws inside Ubuntu 26.04 with the Lyrical build and
test dependencies, Clang 21, GCC 15 headers and Cyclone DDS. Provide a
local XML catalog at /ws/build/schema/catalog.xml for offline manifest
validation. Run `bash /ws/native-build` with 4 GiB RAM and swap disabled.
This uses colcon sequentially, including the original test binaries.
The lifetime probe is a separate CMake project built with colcon.

## Disposable guest

Use an x86-64 KVM host with QEMU, static BusyBox, kmod and cpio.
Set LYRICAL_ROOT to the root filesystem used for the build, WS to the
workspace, KERNEL to a readable guest vmlinuz and MODULES to a directory
with matching uncompressed agnocast, netfs, 9pnet, 9pnet_virtio and 9p
kernel modules. Set HOOK to the extracted 3.0.0 libagnocast_heaphook.so.
Set DRIVER_ID and HOOK_SHA256 from the independent build or package
records. Check the source revision as well. A kernel srcversion alone
does not identify a userland build.

```bash
"$HERE/vm" upstream-tests tests
"$HERE/vm" native-smoke guest
"$HERE/vm" subscriber-churn churn
```

Each command requires a fresh output directory. Inspect console, logs and
inputs.sha256. Only the guest loads the module. Its workspace is read-only.
The test wrapper redirects CTest output and the preload path to the guest
without editing upstream sources. A failed run has no passed status file.
The sample smoke uses the bundled executor, bridge off, discovery agent
disabled and ROS domain 173. It checks separate-process topic delivery
and both service responses. It does not establish network bridge parity.

The lifetime probe uses a persistent local take reader at depth one and
128 messages of 512 KiB each. Compare one reusable publisher with a new
publisher for each sample, destroyed just after returning the reader's
loan or while holding it. Count unique data pointers and sample RssShmem.
These are growth indicators. Allocator reuse alone cannot prove that a
destructor ran. The churn probe separately keeps a publisher alive and
creates then destroys one reader at a time through 16,000 registrations.

Use `python3 "$HERE/report.py" upstream-tests native-smoke subscriber-churn`
to check the completion markers and summarize the results. Stock 3.0.0
fails the churn check. Treat that failure as control evidence only after
checking the registration number and error recorded in [the journal](JOURNAL.md).


## Shared transport

Use a separate, clean workspace for the split. From the checkout, copy
`src`, `qualification` and `qualification/v3/lifetime` to the workspace as
`src`, `qualification` and `lifetime`. Keep the same container, XML catalog,
memory limit and /ws mount as the baseline. Inside the container run

```bash
bash /ws/qualification/v3/split-build
```

The two clients share one `libagnocast.so`. This name is required by
the released 3.0.0 heap hook. The native client builds as
`libagnocast_client.so` and keeps the CMake target `agnocast`.
The RMW can be built without the native client. Both use the same
process registration, named pools, unlink worker, loan counter, endpoint
ioctls, receive lock and reference releases. Only the native client
supplies the optional startup hook for native discovery and bridging.
The RMW uses its own graph and gateway.

Build the pilot module from this checkout in a fresh directory on the host.
Dereference the symlink to the shared ioctl header. These commands assume
that the host and guest use the same kernel release and headers.

```bash
cp -aL agnocast_kmod module
make -j1 -C /lib/modules/$(uname -r)/build M="$PWD/module" modules
```

Copy module/agnocast.ko to the pilot guest module directory. Preserve the
stock module directory separately. Use the guest variables above with WS
pointing to the split workspace and the same 3.0.0 hook for both drivers.
Select MODULES for the pilot first. The runner requires new output paths.

```bash
export DRIVER_ID=$(modinfo -F srcversion "$MODULES/agnocast.ko")
"$HERE/vm" pilot-rmw rmw
"$HERE/vm" pilot-smoke guest
"$HERE/vm" pilot-churn churn
"$HERE/vm" pilot-native tests
export MODULES="$STOCK_MODULES"
export DRIVER_ID=$(modinfo -F srcversion "$MODULES/agnocast.ko")
"$HERE/vm" stock-rmw stock
```

Set STOCK_MODULES to the reference directory before the switch. Both
drivers report 3.0.0. The pilot requires a successful capability check.
The stock control requires compatibility status and rejection by the
strict check. Both run the transport probe and the same RMW suite.
Stock publisher teardown cannot return history allocations to a
long-lived process. Passing these functional tests does not qualify it
for repeated publisher replacement.

## Reliability qualification

Include the repository's examples directory in the split workspace. After
split-build, run the following in the same Lyrical container.

```bash
bash /ws/qualification/v3/extra-build
```

From the host, select the extended module and the split workspace as above.
Keep an unchanged control and a separate workspace for any candidate.
Run each command with a fresh output directory.

```bash
"$HERE/vm" contracts rmw
"$HERE/vm" client tests
"$HERE/vm" replacement reliability
"$HERE/vm" pressure pressure
"$HERE/vm" gateway gateway
"$HERE/vm" rehearsal soak
python3 "$HERE/report.py" contracts client
```

The replacement test keeps one reader across 2,048 writers, checks a
256 KiB loan after each writer is destroyed and then returns it. A 16 MiB
allowance above the first 256 iterations catches linear shared RSS growth.
Separate processes test owner death, reader death and a missing pool.
Pressure reserves up to 1.5 GiB inside the guest. It cannot guarantee a
particular distribution of free physical pages.

The gateway test uses Cyclone DDS on loopback. It checks lifecycle,
automatic discovery, route removal, rediscovery and MCAP readback.
The rehearsal runs continuous Python traffic and native samples together.
It checks for resident pool pages, peer replacement, gateway routing,
recording and the short buffer and executor tests. Check the guest's
status file, console and logs/result/events.jsonl. Missing status means
the run did not qualify. An interrupted run cannot count as a pass.

Only launch the eight-hour run after selecting a build and passing the
one-minute rehearsal on it. The runner compares the recorded input hashes
and paths, excluding the duration. Leave the workspace unchanged. Create
overnight/logs/STOP to request an early stop.

```bash
export REHEARSAL="$PWD/rehearsal"
SOAK_SECONDS=28800 "$HERE/vm" overnight soak
```

### Inject a receive allocation failure

Use the matching kernel headers on the host. The following creates a
separate **guest-only** module. Never install it or load it on the host.
It returns ENOMEM before the receive allocation on topics containing
`/active/`. Run this control once per workspace in a subshell.

```bash
bash "$HERE/fault-module" fault-build
(
  export MODULES="$PWD/fault-build/live"
  export DRIVER_ID=$(modinfo -F srcversion "$MODULES/agnocast.ko")
  "$HERE/vm" allocation-failure fault
)
```

For the failing control, build revision a50b697 in a separate
workspace with the same guest modules. It blocks an unrelated transfer
and the event executor misses the diagnostic. Both fixes are active in
the current source. The affected reader must fail, another topic must
still deliver, and each executor must report the error once. The
admission programs intentionally exit 1. A hang, silent exit or
duplicated diagnostic fails the check.

The optional kvcalloc patch is a separate kernel experiment. Keep it out
of the userspace comparison.

### Payload rehearsal

Use separate copies of the coupled and split installs, including build/schema.
Copy the header-only agnocast_buffer install from the split build into
the coupled workspace for CMake discovery. From each workspace root on
the host, set EXPERIMENT to the Autoware transport experiment repository.
The staging script pins the payload source and standalone CIE revision.

```bash
bash "$HERE/payload/stage" "$EXPERIMENT"
cp "$HERE/payload/compile" .
```

Run `bash /ws/compile` from /ws inside the container. Select each workspace
and matching driver on the host, then run `"$HERE/vm" smoke payload` with
a distinct output directory for each combination. The coupled control
can use either module. The split RMW requires deferred history.
These smoke runs check frame delivery and ordering. They produce no
latency CSV. Do not compare guest timings or reuse the 2.x launch paths.

## Matched single-hop campaign

Run from this checkout. The campaign uses the build directories on the
qualification laptop. Keep the qualified split workspace at build/trial/ws
and its one-minute guest result at build/trial/rehearsal-final. The trial
environment file sets WS, KERNEL, MODULES, HOOK, HOOK_SHA256, DRIVER_ID
and LYRICAL_ROOT as above. Use absolute paths or paths relative to
build/trial. Make the extended module available at build/split/live/agnocast.ko.

Stage the payload probe as above in two fresh workspaces.

* In build/paired-split/ws copy the trial install and build/schema.
* In build/paired-coupled/ws copy the unmodified native src, install
  and build/schema. Copy the trial rcl, rclcpp and agnocast_buffer
  package prefixes into install. The payload compile script rebuilds
  agnocastlib from the coupled source against this overlay.

Keep the module idle. The optional load-driver helper is specific to
this laptop and module hash. It leaves the installed DKMS default intact.
Run it only when switching from the previous pilot or stock driver.

```bash
qualification/v3/load-driver
qualification/v3/campaign smoke
```

The smoke command prints an absolute result directory. Set SMOKE to that
directory. The benchmark compares the input manifest and container image
to the completed smoke before collecting samples. Start only during a
quiet window. A failed launch leaves its logs and stops the run.

```bash
export SMOKE=/absolute/path/to/completed/smoke
qualification/v3/campaign benchmark
```

The six rounds rotate the order of coupled Agnocast, split native,
rmw_agnocast, Cyclone DDS, Zenoh and an extra rmw_agnocast Image
subscriber requesting shared Buffer access. All Agnocast arms use the
extended driver and matching released hook. Native uses bundled CIE.
ROS uses standalone CIE. The shared-view arm covers only Image.
Each full arm sends scalar, IMU, 512-pose Path and 4 MiB Image at 10 and
50 Hz. Each launch checks 60 frames and retains the raw CSV. The report
discards the first ten frames, calculates median and nearest-rank p95
per launch, then reports the median of six paired ratios to each native
reference. Delivery ends at callback entry. Total also includes message
preparation. Callback processing and later copies are outside both.
Inspect per-launch data for outliers, particularly for p95 with 50 samples.

The guest soak runs separately and takes an exclusive lock shared with
the benchmark. The rehearse command runs for one minute. The soak command
requires the frozen rehearsal manifest and prints its output directory.
Keep the host awake. To stop gracefully create logs/STOP in that directory.

```bash
qualification/v3/campaign rehearse
qualification/v3/campaign soak
```

### Packed metadata qualification

Keep the pre-change trial and paired prefixes above as controls. The
default campaign now uses build/verified for the patched RMW. Set
WORKSPACE=trial only for reproducing the earlier configuration. The
two builds use different private Buffer routes. Each launch uses one
build for both endpoints.

From the repository root, create a separate workspace. The build helper
mounts the selected workspace at /ws. The compile script from the
profile experiment rebuilds only rmw_agnocast with tests enabled.
The trial workspace supplies all remaining packages.

```bash
q=$PWD/qualification/v3
mkdir build/verified
cd build/verified
cp ../profile-packed/{env,compile,build} .
cp -a --reflink=auto ../trial/ws .
cp -a ../../src/rmw_agnocast/. ws/src/rmw_agnocast/
diff -qr ../../src/rmw_agnocast ws/src/rmw_agnocast
bash build
source ./env
"$q/vm" check-rmw rmw
"$q/vm" check-reliability reliability
"$q/vm" check-pressure pressure
"$q/vm" check-gateway gateway
SOAK_SECONDS=60 "$q/vm" check-soak soak
cd ../..
"$q/campaign" smoke
```

Use the absolute smoke directory printed by the last command. The
campaign checks each guest manifest before launching the host probes.
The verified one-minute rehearsal is check-soak. It also pins the
inputs for a later eight-hour soak.

```bash
export SMOKE=/absolute/path/to/verified/smoke
"$q/campaign" compare
"$q/campaign" benchmark
```

Compare runs six balanced rounds of 4 MiB Image at both frequencies.
Coupled and native use the original and split clients. The base and
baseview controls use the trial RMW. The rmw and view arms mount the
verified package over the same split prefix. The two view arms request
shared bytes explicitly. Check paired_vs_base for ordinary delivery
and paired_vs_baseview for the view. The benchmark command restores
the six-arm matrix above, with the verified RMW for rmw and view.
Each RMW arm checks the library digest inside the container.

For a completed directory in RESULT, reconstruct the statistics with
the corresponding command. The last command works with either directory.

```bash
COMPARE=1 python3 qualification/v3/payload/report.py "$RESULT"
python3 qualification/v3/payload/report.py "$RESULT"
python3 qualification/v3/payload/launches.py "$RESULT"
```

The launch report includes child user and system CPU seconds over all
60 frames and process startup and shutdown. The Zenoh router runs
separately. Interpret CPU comparisons as application costs only.
For the full benchmark, a Cyclone 50 Hz Image failure is retained in a
failed-* directory and the complete block is repeated once. Count and
disclose failed attempts separately. Any repeat failure stops the run.
