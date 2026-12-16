# Repeating the publisher history qualification

Use a quiet machine with the 2.4.1 module and packaged hook. These are
incremental scripts for the provisioned Lyrical laptop. They need the
[earlier frozen suite](../../final-19183e3/method.md) in autoware-buffer-clean
at a39a35878, its prepared final-19183e3 scripts, Docker and KVM.
Follow the [deployment soak](../deployment-soak/README.md) to prepare the
stock and deploy guest launchers, Lyrical bundle, cleanup-build wrapper,
timing binary and common rcl overlay. No module replacement on the host.
Use a fresh qual-f174074 directory. Reusing prior CSVs would mix runs.

The [hashes](artifacts.sha256) are relative to build/early/generic through
the packaged hook, then /tmp/rmw-life. Both RMW builds use Clang 21
Release -O3. The baseline uses rcl-cache/standalone/install from 63b5ad9.
The candidate uses life-19183e3/testinstall from f17407482. Both use the
baseline rcl and rclcpp on the host. The Path runner checks the reader
RMW inode. The road verifier checks the recorded clouds,
and the library checks use process maps. The crop and sync launchers
check the selected package and linker resolution before running.
Native uses the earlier separate binaries and bundled CIE. The RMW uses
standalone CIE where the fixture allows. CPU includes process startup
and shutdown on Path, crop and synchronization. These are graph costs.

Run from autoware-rmw-transport. The map collector is a lightweight
observer for the first road series. It can be stopped if that series
fails. The resume script includes its own map collector.

```bash
p=experiments/rmw-agnocast/standalone/workload-results/history-19183e3/qualification-f174074
p=$(realpath "$p")
bash "$p/driver"
bash "$p/prepare"
bash "$p/host" paths straight nominal double
bash "$p/maps" &
observer=$!
bash "$p/host" fine coarse
wait "$observer"
bash "$p/repeat"
bash "$p/guest"
bash "$p/pinned"
cd ~/workspace/autoware-buffer-clean/build/early/generic/qual-f174074
OPENBLAS_NUM_THREADS=1 python3 "$p/analyze.py" host timing road
python3 "$p/summary.py"
```

For the original run the first native crop attempt used a library built
for the RMW fixture and failed at guard condition creation. Use the
corrected native mount in prepare. The first two valid RMW crop runs
were retained. After the fine-grid failure, repeat and guest ran before
resuming the road pairs with bash "$p/resume". The latter uses a new
candidate3 output directory and preserves the failed candidate2.
Run bash "$p/readback" only against that original failed recording.
The Python analyzer expects two successful runs per road cell.
The readback needs the original bag and clouds.bin. Neither is checked in.

## Measurement boundaries

- Path and straight crop verify all 60 frames and time the last 50.
  Crop sends 32,768 16-byte points at 50 Hz. The fixture reports
  source stamp to sink, including the crop work. This is offered load,
  not saturation throughput. Path rounds 7–10 alone pin reader and
  writer processes to CPUs 4 and 5.
- Three-LiDAR times the 12 full groups per run. The verifier also
  checks the other 12 intentional timeouts and the associated metadata.
- Road includes 285 input groups, MCAP, clustering, tracking, odometry
  and stop filtering. Total starts before preparation. View and copy
  start before publishing. Compare output counts at aligned stamps
  within each grid. The bag verifier also checks the live CRCs.
- Driver uses the existing 256-byte sequence check, four paired guest
  blocks, one and four readers, same candidate transport library. The
  local loop measures 30,000 samples and the paced exchange 1,500.
  Delivery ends at reader admission. It excludes executor dispatch.
- Guest rotates three configurations over three blocks. baseline-vm
  uses the production libraries and stock driver. stockvm uses the
  candidate libraries with stock driver. deploy-vm uses the complete
  candidate. All use the same guest rclcpp and overlaid rcl.
  LIFE creates and closes depth-one publishers without a subscriber.
  The zero-byte row omits publish. The same process then publishes
  1,000 eight-byte and 256 256-KiB strings with fresh publishers.
  Each phase allows 200 ms for cleanup before reading the pool.
  Process CPU includes cleanup in that window. Pool bytes are cumulative
  live allocations, distinct from RSS or backed reusable pages.
- STREAM runs in separate processes with one outstanding String, a
  blocking WaitSet, and a private take in the same process. It checks
  size, sequence and final byte. Measure publish through take after 50
  warm-ups. It exercises the real RMW and module together but excludes
  application scheduling, cross-process mapping and the full road graph.
  Guest times are nanoseconds. Summary columns are p50, p95, CPU per
  iteration and mean elapsed for STREAM. LIFE columns are create p50/p95,
  close p50/p95, CPU per iteration and live bytes.
