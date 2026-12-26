# Which allocations survive publication?

The [earlier replay](README.md) copy-assigned decoded messages into fresh
loans. This experiment separates that preparation cost from a second copy
at publication. It also tests what happens when a producer moves private
storage into a loan.

## Results

The [counts](patterns.csv) are per pass. Each row below combines 20
publications of each of five types. Both native clients behaved identically.
A replacement means the reader received a different shared message object.
When that happened, every inspected non-null allocation changed too.

| Mode | How the publisher fills a fresh loan | Both native clients | Pilot 5 replacements |
| --- | --- | --- | ---: |
| direct | Fill all fields in place | Shared | 0/100 |
| copy | Copy a private message | Shared | 0/100 |
| move | Move a private message | Private live data retained | 100/100 |
| no_storage | Leave one vector empty with zero capacity | Shared | 100/100 |
| shared_spare | Reserve 32 slots in the loan, leave empty | Shared capacity retained | 100/100 |
| private_spare | Move a cleared private vector with 32 reserved slots | Private address retained, no live elements | 100/100 |
| private_live | Move a populated private vector | Private live data retained | 100/100 |
| shared_move | Copy into a temporary inside the loan, then move it | Shared | 0/100 |
| copy_leaf | Copy a populated private vector | Shared | 0/100 |
| copy_cleared | Copy a cleared private vector with 32 reserved slots | Shared, destination capacity zero | 100/100 |

Every native publication retained the original loan. The receiver could
check the full value of 700/1,000 samples in each native run. In 200 the
loan still pointed to live publisher-private data. In another 100 only
unused capacity was private. An empty vector has no elements to read.
The check deliberately skipped full equality in all 300 and never followed
a private pointer. These counts establish provenance, not a crash rate.

All 1,000 Pilot 5 values matched. Of 600 replacements, 300 had a private
allocation and 300 had none. The latter cases were no_storage, shared_spare
and copy_cleared. All four empty cases arrived with zero capacity on Pilot 5.
This balanced input mix does not estimate application fallback frequency.

For DetectedObjects, TrackedObjects and PredictedObjects, the varied field
was the last object's footprint. In private_live and private_spare, its
classification remained shared before publication. Pilot 5 replaced that
classification in all 60 samples per case. Both native clients preserved
it in all 60. The same whole-message cost occurred for all three empty
cases with no private storage. For Trajectory and Path the varied field was
the outer vector. A 96-character frame ID provided independent storage.

## Method and limits

The [probe](probe/patterns.cpp) checks source and destination addresses
before publishing. Each process identifies its own Agnocast mapping.
The reader takes a loan in a separate process and examines only fields
reachable through shared storage. It checks the shared classification
even when the footprint has a private address. A private outer vector
ends traversal. Sender and receiver compare values against independently
built fixtures wherever the full payload is accessible. The same-address
mapping and empty vector data pointer observations apply to this Linux
and libstdc++ setup. The private-spare result tracks address retention
from the writer, without measuring capacity through a private pointer.

Use in-place construction for zero-copy preparation. Copying existing
private data into a fresh loan can pay the copy once on either stack.
Moving a container can transfer its original allocation unchanged.
Pilot 5 currently rejects every empty sequence because its generic
introspection path cannot establish allocation ownership at size zero.
An optimization should first prove zero capacity or prove the reserved
range belongs to the publisher pool. Keep the fallback for private or
unknown storage.

## Reproduce

Use the frozen underlays, Lyrical root and extended driver from the
[replay](README.md). The container expects the same road prefix but
these fixtures are generated in memory. No dataset capture is needed.
Run from the checkout root with the driver idle. Each build uses one
worker. The report checks both processes' library fingerprints against
the recorded hashes and excludes addresses from the CSV.

```bash
q=$PWD/qualification/v3/nested
b=$PWD/build/allocation26
for arm in p5 coupled native
do
  bash "$q/container" "$arm" patterns-build || exit 1
done
for arm in native coupled p5
do
  bash "$q/container" "$arm" patterns-run || exit 1
done
python3 "$q/patterns.py" > "$b/first.csv"
for arm in p5 coupled native
do
  bash "$q/container" "$arm" patterns-run || exit 1
done
python3 "$q/patterns.py" > "$b/repeat.csv"
cmp "$b/first.csv" "$b/repeat.csv"
cmp "$b/repeat.csv" "$q/patterns.csv"
```
