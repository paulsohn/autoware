# Velodyne scan reset investigation

B5's top LiDAR container loaded a VLS128 decoder. Four more traced launches
(A8 B8 B9 A9) delivered 618 stamps each with full NDT coverage. A9 missed
the cloud and pose p95 budgets. None reproduced the abort. The original B5
stack is unavailable, so the mechanism below remains a likely explanation.

## Decoder defect

Nebula 1.2.0 declares an uninitialized signed int max_pts_ in each VLS128,
VLP16 and VLP32 decoder. Its only uses are three overflow buffer reservations
per decoder. On the packet following scan completion, check_and_handle_scan_complete
calls reset_pointcloud, then reset_overflow. Even the empty overflow path reads
the indeterminate member. This is undefined behavior. In this build the signed
load can become a huge unsigned element count that exceeds vector::max_size().
The resulting length_error can occur before allocating any memory.

The standalone fixture constructs a decoder in prefilled storage, calls its
public reset twice and destroys it. It never initializes a node, communicates
or spins. RCL's startup check still requires a plugin. Both plugin selections
gave the same results, without preloading heaphook. Text extracts retain fill
values, exceptions and decoder offsets. Each row covers all three models.

| Storage before construction | Original | Without unused reserves |
| --- | --- | --- |
| 0x00 | 3 pass | 3 pass |
| 0xff | 3 length errors | 3 pass |
| 0xa5 | 3 length errors | 3 pass |

Removing the unused member and all nine reserve calls leaves normal vector
growth and capacity retention across clear(). No assumed scan size is needed.
This temporary change has only been tested on reset. Before adoption check
the three wrapper bag-to-PCD tests, the real decoder companion and paired
full graph replays. Review the separate back() after pop_back() in get_pointcloud
if investigating other scan-boundary failures.

## Reproduction

Use Bazel worktree 74ddc03458df56264bea459bc489032ecec82828. Set evidence
to this directory, scratch to a fresh absolute path visible in Bazel's sandbox
outside /tmp, and plugin to the directory containing either plugin from the
parent experiment. Set trace to the absolute liblength_trace.so path from
the [regression fixture](../README.md). Use a single build job with a 6 GiB
scope limit, no swap and the same 4 GiB host reserve as the parent replay.

```bash
mkdir -p "$scratch"
cp -r src/sensor_component/external/nebula/src/nebula_velodyne/nebula_velodyne_decoders "$scratch/original"
cp "$evidence/check.cpp" "$scratch/original/"
cat "$evidence/check.bazel" >> "$scratch/original/BUILD.bazel"
cp -r "$scratch/original" "$scratch/fixed"
sed -i '/int max_pts_;/d' "$scratch"/fixed/include/nebula_velodyne_decoders/decoders/vl*_decoder.hpp
sed -i '/overflow_pc_->reserve(max_pts_);/d' "$scratch"/fixed/src/decoders/vl*_decoder.cpp
```

Run for original and fixed, repeating the executable for each plugin.
The exit code counts caught exceptions, six for original and zero for fixed.

```bash
variant=original
systemd-run --user --scope -p MemoryMax=6G -p MemorySwapMax=0 bazel --batch build --config=runtime --config=linux-x86_64 --jobs=1 --lockfile_mode=error --override_module=nebula_velodyne_decoders="$scratch/$variant" @nebula_velodyne_decoders//:check
out=bazel-out/k8-fastbuild-linux-x86_64/bin/external/nebula_velodyne_decoders+
env RMW_IMPLEMENTATION=rmw_agnocast LD_LIBRARY_PATH="$plugin:$out/check.runfiles/_main/lib" LD_PRELOAD="$trace" "$out/check"
```

Original library SHA-256 matched both replay trees and the restored output,
ed3b87085c6a692036255d0919b8005ab3bc6541abe158c36fa12ececbba141e.
Subtract one from the captured return addresses to resolve the throwing calls.
Each resolves to reset_overflow in the corresponding decoder.

```bash
addr2line -Cf -e "$out/libnebula_velodyne_decoders.so" 0xe74a 0xb2ca 0xcf7a
```
