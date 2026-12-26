# Cyclone DDS shared-memory control, 0B

This study uses the Lyrical fixture for Pilot 5 at 06d80e6. Its installed rmw_cyclonedds_cpp 4.1.5 loads Cyclone DDS 11.0.1 with the optional libpsmx_iox plugin. That library uses **classic iceoryx 2.0.6** and RouDi. [iceoryx2](https://iceoryx.io/) is a different implementation. The study makes no performance claim about iceoryx2. All applications here use rclcpp. Only the diagnostic inspects DDS data directly.

## What worked

* Default loopback delivered all seven message cases. Enabling the installed plugin stalled CIE initialization even for Int64. RouDi rejected an unbounded history capacity. The same happened with [ROS PR 586](https://github.com/ros2/rmw_cyclonedds/pull/586) alone. The final writer registration in the trace was rt/cie_thread_configurator/callback_group_info with transient-local KEEP_ALL and history depth -1. The [11.0.1 plugin](https://github.com/eclipse-cyclonedds/cyclonedds/blob/11.0.1/src/psmx_iox/src/psmx_iox_impl.cpp#L294-L301) converts the depth to an unsigned capacity. The installed RouDi reported failure decoding 18446744073709551615.
* [ROS issue 585](https://github.com/ros2/rmw_cyclonedds/issues/585) documents a separate CDR framing failure for serialized data. The stock CIE stall happens earlier. We used the proposed PR 586 fix for subsequent PSMX delivery tests. We did not isolate a stock dynamic-message CDR failure on this machine. The PR serializes through a temporary and rebuilds the CDR representation at the receiver.
* With PR 586, EventsCBG delivered all seven cases. For CIE we additionally disabled PSMX on transient-local KEEP_ALL endpoints in [the study overlay](history.patch). This preserves DDS history and leaves eligible sensor traffic on PSMX. The better place to reject an unrepresentable QoS is the plugin's eligibility check. This experiment excludes all PSMX providers for that QoS. Do not infer a general RMW policy or complete QoS qualification.
* [Reader ingress](ingress.csv) records 12 samples of each type in each successful check. The six dynamic cases also passed with loan requests enabled. The application checks that the Cyclone publisher cannot offer a ROS message loan for those types. The raw Int64 control uses the usual benchmark setting with ROS loans disabled. Raw DDS storage alone does not establish an application loan.
* [Branched crop](crop.csv) checked 60 sequence IDs at both sinks and 240 serialized PointCloud2 receptions. Each filter reported 60 private inputs and zero views. All messages used normal CPU storage. No ROSIDL shmem backend was requested. The earlier explicit Buffer descriptor case is outside this study.

## Reproduction

Run from this directory with the original Lyrical image, driver, frozen graph and payload fixtures still present. Use a fresh absolute OUT under an ignored build directory. The upstream diff is pinned by checksum and was obtained at head 706083e72a1e667925f1816713986d3551f1a17b. Stop if either checksum differs.

```bash
export FIXTURE=$HOME/workspace/rmw-agnocast-v3/build/bench-06d80e6
export OUT=$HOME/workspace/rmw-agnocast-cyclone0b/build/repeat-0b
mkdir -p "$OUT/ros"
curl -fsSL https://codeload.github.com/ros2/rmw_cyclonedds/tar.gz/refs/tags/4.1.5 -o "$OUT/base.tgz"
curl -fsSL https://github.com/ros2/rmw_cyclonedds/pull/586.diff -o "$OUT/fix.diff"
echo "fd6b334221a5980fb6f12244dc1f68d15bd95579843c8aa87c588da3de6f22f7  $OUT/base.tgz" | sha256sum -c
echo "8a8f7e93a6ae11edd56cae53c6f6008fc06deae7a6a87383369b9edf14d4a2fd  $OUT/fix.diff" | sha256sum -c
tar -xzf "$OUT/base.tgz" --strip-components=1 -C "$OUT/ros"
patch --fuzz=0 -d "$OUT/ros" -p1 < "$OUT/fix.diff"
bash run build
bash run udp control
bash run events udp events-control
bash run overlay
bash run patched events iox events
bash run patched iox patched-first scalar
patch --fuzz=0 -d "$OUT/ros" -p1 < history.patch
bash run overlay
bash run patched iox cie
bash run patched iox loans dynamic imu path trajectory lane small image
bash run patched iox crop
systemd-inhibit --what=idle:sleep bash compare
bash run patched iox allocator faults-iox
bash run patched udp allocator faults-udp
```

The patched-first scalar is the expected CIE registration failure. The checker bounds each pair at six seconds and preserves child exit codes in results.csv. It continues collecting cases even after a failure. Run the final validator from OUT.

```bash
study=$PWD
cd "$OUT"
python3 -B "$study/summary.py"
```

The containers use an isolated network namespace, 1 GiB of shared memory, 4 GiB RAM with no extra swap and serial colcon Release builds. No host installation changes. The instrumented checks log DDS reader submissions, alongside the application's independent content, order and retained-message checks. Only the latter establish successful delivery.

## Interpreting the comparison

[Launches](launches.csv) and [summary](summary.csv) cover four balanced rounds of one-hop CIE at 50 Hz. Each launch sends 60 frames. Ignore ten warmups and take the median of four launch medians and the median of the four inclusive p95s. The default installed Cyclone control is stock. The two locally rebuilt controls use the same overlay over loopback (udp) and iceoryx (iox). The latter requires both patches. Pilot uses the frozen updated build and the extended driver. Only imageView requests the Agnocast Buffer backend. Delivery starts before publish. Total includes preparation. CPU seconds cover publisher and subscriber processes including startup, excluding RouDi. Loopback traffic includes discovery. The timed path has no diagnostic library. The SHM traffic guard rejects gross fallback. It cannot certify every individual frame.

[Allocator check](allocator.csv) is separate. Each transport has two default and two modified runs in reverse pairs. Only the publisher gets MALLOC_MMAP_THRESHOLD_=16777216 and MALLOC_TRIM_THRESHOLD_=33554432. Each row reports the last observed publisher minor fault count including startup and 60 frames, and medians after ten warmups. It demonstrates allocator sensitivity. It does not isolate which allocation or threshold matters, or qualify a permanent memory policy. These are exploratory laptop results, outside the main promotion benchmark.
