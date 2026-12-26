# When every dynamic allocation is private

The [storage qualification](../README.md) found that generated relocation
lost to Pilot 5 on a Path with 512 poses and 48-character frame IDs.
The application built the value before taking a loan, then moved it into
the loan. The root was shared, but every external allocation was private.

## What costs time

The generated visitor moves each pose into a new shared vector, then
visits the children and replaces each private string. This preserves
shared children when present. With all-private input there is nothing to
reuse. A typed copy constructs the vector and its strings together.
Both approaches must copy the private bytes.

We tested four policies. The last three load the same candidate RMW and
transport from 02b176c. Only test libraries differ between them.

- **base** runs Pilot 5 at 8064a21, with its original whole-message fallback.
- **generated** runs the unmodified selective relocation visitor.
- **early** scans a failed loan for any reusable external storage. If none
  exists, it asks the RMW for the ordinary whole-message fallback.
- **typed** performs the same scan. If it finds nothing reusable, it
  copy-constructs a replacement under the shared allocator and moves it
  into the original loan. The move assignment must be nonthrowing.

The two experimental visitors ignore inline string data because it moves
with its containing object. Both retain selective relocation if even one
external allocation is shared. Already valid loans skip the extra scan.
The RMW still rechecks a repaired loan before publishing and retains its
ordinary fallback on failure. The scan and copy live in the probe only.

## Results

Publisher wall time in µs, median / p95. Each cell is the median of eight
block statistics. The first four rows use the rebuilt probe. The rest
come from the Path size sweep.

| Input | Pilot 5 | Generated | Early fallback | Typed |
| --- | ---: | ---: | ---: | ---: |
| 512 poses, all private | 25.74 / 27.72 | 27.36 / 31.52 | 27.28 / 30.47 | 24.02 / 26.05 |
| 512 poses, one private frame ID | 25.50 / 30.21 | 10.93 / 12.14 | 11.08 / 12.08 | 11.19 / 11.90 |
| 100 detections, all private | 26.19 / 28.75 | 13.32 / 16.27 | 25.46 / 28.59 | 12.13 / 13.34 |
| 100 detections, one private footprint | 25.80 / 28.09 | 5.55 / 7.18 | 5.62 / 5.84 | 5.63 / 6.31 |
| 10 poses, all private | 2.49 / 2.66 | 2.69 / 2.88 | 2.88 / 3.07 | 2.70 / 2.96 |
| 128 poses, all private | 7.90 / 8.43 | 8.14 / 9.48 | 8.49 / 9.10 | 7.39 / 8.14 |
| 512 poses, private vector and inline strings | 14.14 / 14.53 | 13.63 / 14.08 | 14.60 / 15.06 | 11.91 / 12.49 |
| 512 poses, only last string shared | 26.70 / 27.85 | 29.08 / 31.84 | 28.92 / 32.43 | 29.52 / 32.82 |

Across all three series the typed copy beat generated relocation on the
fully private 512-pose Path in 24/24 block medians and 23/24 p95s.
It beat Pilot 5 in 23/24 medians and 19/24 p95s. Publisher thread CPU
medians also favored typed over generated in 24/24 blocks. This points
to publisher work. We did not isolate allocator, destruction and traversal
costs individually. Simply requesting the ordinary fallback after the
same scan barely improved the Path median and lost much of the detection
benefit.

Keep this as a candidate. A 10-pose Path gained nothing. The extra pass
cost about 0.11 µs in paired medians for a Path with one private string
in both main series. Finding a single shared string at the end of the
512-pose vector cost 0.55 µs in the sweep. The fixtures do not establish
how often applications publish fully private loans. Before generalizing,
check the allocation mix and consider collecting reuse information during
inspection without slowing valid loans. Also bound the stack cost of a
temporary message and qualify allocation failures for this copy path.

## Reproduce

Follow the [parent setup](../README.md#reproduce) through the cost build.
Run from the worktree root with the extended 3.0.0 driver. The first
series reused the original probe. The confirmation rebuilt its default
configuration after adding the separate size sweep.

```bash
s=qualification/v3/nested/storage
bash "$s/container" density
bash "$s/dense/run" cost
python3 "$s/dense/analyze.py" cost
bash "$s/container" breadth
bash "$s/dense/run" breadth
python3 "$s/dense/analyze.py" breadth
bash "$s/container" cost
bash "$s/dense/run" confirm
python3 "$s/dense/analyze.py" confirm
```

The Lyrical Release builds used Clang 21 and one build job. Writer and
reader ran on CPUs 4 and 6, with one outstanding loan and balanced launch
order. No quiet window was reserved. Each block measured 200 publications
per case after 20 warmups (25 in the sweep). Timing covers only the
publish call. Preparation, receipt and acknowledgment are outside it.
The receiver checked values and pool residency. The analyzer compared
root, outer vector and first and last child addresses and checked the
core runtime library hashes. All 227,200 transfers including warmups
passed. Minimum sampled host MemAvailable was 17,003 MiB.

The [initial](cost-summary.csv), [sweep](breadth-summary.csv) and
[confirmation](confirm-summary.csv) tables include CPU time and median
paired differences in µs. Negative differences favor the row's policy.
The corresponding block tables retain individual statistics.
