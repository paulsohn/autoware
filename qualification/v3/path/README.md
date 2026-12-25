# Reusing released dynamic messages

This diagnostic patch targets 0496036. Leave the pilot and the verified
workspace unchanged. Use the extended 3.0.0 module, the verified workspace
from the [packed comparison](../README.md#packed-metadata-qualification),
and the [label probe](../copy/README.md). The probe uses standalone CIE
for ROS and bundled CIE for the split native reference. It verifies the
preceding message again at the next callback.

From the checkout root run these commands in a fresh build directory.

```bash
q=$PWD/qualification/v3
mkdir build/path-reuse
cd build/path-reuse
cp ../trial/{env,compile,build} .
cp -a --reflink=auto ../verified/ws .
patch -d ws -p1 < "$q/path/reuse.patch"
bash build
source ./env
"$q/vm" contracts rmw
cd ../..
python3 "$q/path/stage.py"
bash build/path-run/run smoke
```

Use the absolute smoke path printed above as SMOKE. Run on an idle host.
Use the absolute measure path as RESULT.

```bash
SMOKE="$SMOKE" bash build/path-run/run measure
python3 "$q/path/report.py" "$RESULT"
bash "$q/path/lifetime"
```

The six rounds use all permutations of base, reuse and native. Path
contains 512 poses. Per-pose frame IDs have 80 bytes for path, nine
for pathShort and zero for pathEmpty. See the [profile](../profile/README.md)
for interval definitions. The report uses microseconds, with launch
medians and nearest-rank p95 after ten warmups. Ratios pair the same
round before taking the median. The separate lifetime check holds frame
zero across 59 subsequent frames and varies sequence sizes and strings.
It inspects the capacity of frame 29 after a large decrease in size.

The prototype gives each writer one spare initialized object. Only a
complete typed copy can consume it. Application loans still start empty.
The release callback also runs for rejected publications, which never
entered history. The raw address parameter in the experimental transport
API does not prove ownership. A supported API would need to bind a
released allocation to its publisher, preserve failure cleanup and bound
the retained memory across the writer and history.
