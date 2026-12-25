# Pilot 5 on Agnocast 3.0.0

## Baseline

The reference is the unmodified AWF tag 3.0.0, commit
`cf62796f7b4953001584307b28033b1d982bccff`. Use its source tree for
the baseline. The enclosing repository's old Pilot packages are reference
material and must stay out of the build. Keep independent install prefixes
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
