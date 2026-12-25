# What does bounding a released sample cost?

These are isolated experiments against f486404. Keep the extended 3.0.0
driver loaded and idle. No host install or system preload changes are
needed. The [Path workspace](../path/README.md) supplies path-run,
path-held, copy-probe and the verified pilot. The three patch files are
inputs, not changes to the installed packages.

## Two candidates

* Shape accepts a released object only when the sequence and string
  lengths match the next complete overwrite. The layout is resolved
  from introspection at endpoint creation. Unsupported layouts keep
  the pilot path. This first screen retains the previous prototype's
  raw pointer API and cannot limit the idle cache by bytes.
* Meter adds a transport-owned slot. The publisher can populate it only
  from the kernel's release list. One RMW writer serializes sends. A
  borrower detaches the object atomically and obtains a fresh control
  block. A C++ application still fills a private loan and can hand it to
  another thread. CDR publication and application loans never receive
  the old object. A missing meter disables recycling.

Meter reads a thread-local cumulative shared allocation counter. TLSF
usable sizes plus a granule per allocation conservatively include the
header. Transient allocations are counted too. Reallocation is charged
at full new size. The counter uses initial-exec TLS to avoid a recursive
allocation from a dynamic TLS lookup. Reuse requires observed nested
allocation on the first copy. An additional allocation on a reused
copy makes that sample ineligible for further reuse. The publisher
stores a private charge after the sample header.

The 8 MiB limit reuses the magnitude of the existing Buffer reservation
budget as an experimental ceiling. It is shared by spare slots in this
RMW library, separate from Buffer reservations. It does not cap live
history, application loans, total process memory or allocator fragmentation.
The slot releases credit on checkout or writer destruction. Budget denial
falls back to ordinary destruction. There is no global eviction on pool
exhaustion. The hook uses rlsf's unstable size API. These are design
tradeoffs to review before adoption.

## Reproduce

Run from the checkout root, one command at a time. Set AWF to the Agnocast
source repository with tag 3.0.0. The host needs the Rust toolchain and
cached dependencies for offline Cargo. Run Cargo from the parent of the
crate to use the local cache. The measurements used rlsf 0.2.3 and libc
0.2.191. Only the meter processes preload this build.

```bash
q=$PWD/qualification/v3/recycle
mkdir build/path-shape build/path-meter
cd build/path-shape
cp ../trial/{build,compile,env} .
cp -a --reflink=auto ../verified/ws .
patch -d ws -p1 < "$q/shape.patch"
bash build
source ./env
"$q/../vm" contracts rmw
cd ../..
bash "$q/screen" shape
cd build/path-meter
git -C "$AWF" archive 3.0.0 agnocast_heaphook | tar -xf -
patch -p1 < "$q/hook.patch"
cargo build -j1 --offline --release --manifest-path agnocast_heaphook/Cargo.toml
cargo test -j1 --offline --manifest-path agnocast_heaphook/Cargo.toml -- --test-threads=1
cp ../trial/{build,compile,env} .
cp -a --reflink=auto ../verified/ws .
patch -d ws -p1 < "$q/meter.patch"
echo 'export HOOK=$PWD/agnocast_heaphook/target/release/libagnocast_heaphook.so' >>env
echo "export HOOK_SHA256=$(sha256sum agnocast_heaphook/target/release/libagnocast_heaphook.so |cut -d' ' -f1)" >>env
bash build
source ./env
"$q/../vm" contracts rmw
cd ../..
bash "$q/check"
bash "$q/screen" meter
bash "$q/budget"
bash "$q/writers"
python3 "$q/report.py" "$(head -1 build/path-shape/measure.log)" "$(head -1 build/path-meter/measure.log)"
```

Each screen checks the held reader, then runs four paired rounds with
the [Path cases](../path/README.md). Each compares to the unmodified
pilot using the released hook. The interval columns use microseconds.
The budget probe keeps the first sample live, varies nested strings
independently from sequence length, exceeds the byte limit, then
returns to smaller messages. The writers probe uses three transient
local writers, destroys one, then exercises four simultaneous sending
threads. Its measurements are allocator charges per publish.

## Full pilot comparison

```bash
cd build/path-meter
source ./env
"$q/../vm" check-reliability reliability
"$q/../vm" check-pressure pressure
"$q/../vm" check-gateway gateway
SOAK_SECONDS=60 "$q/../vm" check-soak soak
cd ../..
python3 "$q/matrix.py"
bash build/meter-matrix/campaign smoke
```

Set SMOKE to the printed absolute smoke directory and reserve a quiet
host. Set RESULT to the absolute benchmark directory.

```bash
SMOKE="$SMOKE" bash build/meter-matrix/campaign benchmark
python3 build/meter-matrix/payload/report.py "$RESULT"
python3 qualification/v3/payload/launches.py "$RESULT"
```

The [pilot campaign](../README.md#matched-single-hop-campaign) gains
two controls. Base and baseview are the verified packed pilot. Rmw
and view are the metered candidate. Both view arms request shared
Image bytes. Coupled, native, Cyclone DDS and Zenoh stay unchanged.
The two native references and both base arms use the released hook.
Each arm occupies each position once. Each timed launch checks 60
frames. Median and p95 exclude the first ten. Use the paired ratios
to base and baseview for the effect of the complete candidate.

## Follow-up checks

Run each once from the checkout root after the matrix finishes. The
repeat uses the same binaries and launch checks, with eight alternating
pairs of shared Image controls. The Cyclone DDS diagnostic rebuilds
only a disposable payload fixture. It logs the failed assertion and
checks unexpected frame contents at 50 Hz with queue depths 4 and 60.

```bash
bash "$q/repeat"
bash "$q/cyclone"
mkdir build/path-meter/control
git -C "$AWF" archive 3.0.0 agnocast_heaphook | tar -xf - -C build/path-meter/control
cd build/path-meter
for crate in control/agnocast_heaphook agnocast_heaphook
do
  cargo test -j1 --offline --manifest-path "$crate/Cargo.toml" -- --test-threads=1
  cargo test -j1 --offline --release --manifest-path "$crate/Cargo.toml" -- --test-threads=1
done
cd ../..
bash "$q/indirect"
```

The direct release tests have known failures in this environment.
The indirect probe changes test calls only in disposable copies.
Cargo unit tests compile with cfg(test), which excludes the meter.
Use the preloaded runtime checks and budget probes above to exercise it.
