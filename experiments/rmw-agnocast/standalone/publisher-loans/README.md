# Dynamic byte Buffer publisher loans

Compare two processes using the same rmw_agnocast library and the same
rclcpp Image publisher. The only middleware setting changed within each
pair is ROS_DISABLE_LOANED_MESSAGES in the writer. The reader requests
the Agnocast view and uses a single-threaded executor with default RMW
reader workers. This measures one local edge, without an Autoware filter,
network gateway or recorder.

Each process pair sends 240 mono8 images at 50 Hz. Four rounds rotate
the four cases. The fixed stream uses 512 KiB images. The variable stream
repeats 512, 512, 256, 512, 64 and 64 KiB. That sequence exercises reuse,
the half-capacity boundary, growth and shrinkage. The runner checks
all bytes and frame order and compares writer and reader addresses on
every frame. The transport maps shared allocations at the same virtual
address in both processes. The CSV records only the transfer flag.

## Reproduce on the colcon experiment host

Use the guarded Lyrical setup described under "Portable dynamic byte Buffer
publisher loans" in the buffer journal. Build with BUILD_TESTING enabled.
The helper reuses the Clang flags and link dependencies from the colcon
Unix Makefiles build of buffer_check. Place this directory under the same
build root as testobj and testinstall. In the build container run

    python3 "$q/publisher-loans/build.py"

In the isolated runtime with the tested overlay, set AGNOCAST_HOOK to the
absolute path of the matching heap hook and RMW_IMPLEMENTATION to
rmw_agnocast. Leave LD_PRELOAD unset in the Python controller. Run with
Python assertions enabled and a writable working directory.

    python3 "$q/publisher-loans/run.py" > frames.csv
    python3 "$q/publisher-loans/summarize.py"

## Interpretation

All times use the host steady clock. Preparation starts before borrowing
and includes metadata, resize and filling. Delivery starts immediately
before calling publish and ends at callback entry. Total latency spans
both. The publish call can overlap the reader and is reported separately.
The reader checks the bytes after timestamping. These measurements
exclude sensor capture, application processing and time spent waiting
for the next scheduled frame.

The initial 60-frame run showed large startup costs during the first
two size cycles. The longer run excludes three complete cycles (18 frames)
per launch for timing. Both CSV files include startup. The short run used
the same frame pattern and launch order with 60 images and piped reader
output. The long run uses a temporary file for the reader to avoid pipe
backpressure. Report pooled median and nearest-rank p95, plus per-round
medians. Treat the four rounds as repeated runs on one laptop.

## Laptop results on 2026-12-14

Tested experiment 73db8746c and the identical package trees in standalone
6f6cd10 using Clang 21 Release and the 2.4.1 host runtime. All 960 short
and 3,840 long run images passed order, byte and address checks.

Long run, 888 timed frames per row. Latencies in microseconds.

| Input | Publisher | Transfers | Prepare median | Delivery median | Total median | Total p95 |
|---|---|---:|---:|---:|---:|---:|
| Fixed | Local copy | 0 | 16.1 | 100.9 | 117.4 | 179.0 |
| Fixed | Loan | 888 | 28.2 | 70.4 | 102.5 | 171.6 |
| Variable | Local copy | 0 | 14.5 | 79.3 | 92.8 | 174.7 |
| Variable | Loan | 444 | 20.0 | 77.1 | 99.6 | 188.3 |

Fixed-size loans lowered the total median in three rounds out of four.
Reservation and filling cost more, but the delivery savings outweighed that
cost in the pooled result. Variable-size loans transferred half the images.
Their pooled total median and p95 increased by about 7% and 8%, respectively.
Two of four rounds improved at median. The first 512 KiB frame after a
64 KiB frame outgrew its reservation and had a median of 128 microseconds
with loans versus 112 with local allocation. The next 512 KiB frame reused
the reservation and measured 105 versus 111 microseconds.

The shorter run suggested a larger variable-size tail after the same
18-frame exclusion (282.5 versus 158.9 microseconds). That magnitude
did not repeat. Keep the disabled-loan control for irregular producers
and measure the actual sensor trace before assuming a benefit.
