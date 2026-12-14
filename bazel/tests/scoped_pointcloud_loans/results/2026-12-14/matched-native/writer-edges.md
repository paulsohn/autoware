# Which writer benefits from transferring its payload?

The input publisher sends 512 KiB to the crop. The crop publishes 256 KiB
of retained points to the sink. The previous ownership comparison changed
both writers together. To separate them, use the same [probe binaries and
workload](ownership.md#reproduce-the-comparison) for every standalone group.

Set `BENCH_CROP_VIEW=1` in each standalone group. For the four writer
comparisons, enable both-edge codec selection and direct polling on both
receiving topics as in the ownership experiment. Before spawning each child,
clear `BENCH_DONATE`. Set it to `1` only for the following roles:

| Writer arm | Input publisher | Crop output publisher |
| --- | --- | --- |
| Control | Ordinary | Ordinary |
| Input only | Transfer | Ordinary |
| Output only | Ordinary | Transfer |
| Both | Transfer | Transfer |

The sink always consumes a shared view. Each enabled writer checks that its
owned allocation reaches the outgoing frame at the same address. The sink
verifies the order and bytes of every retained point. This intervention
changes both allocation and transfer. Input allocation precedes the latency
timestamp. Crop output allocation occurs inside the measured interval.

Include two more controls in the first rotation: frozen native Agnocast and
standalone shared crop input with ordinary writers, ordinary codec lookup and
receiver workers. Index the modes as native, shared input, writer control,
input only, output only and both. Run six rounds starting with indices
`0 1 5 2 4 3` and shifting each index by one modulo six per round. After
the first rotation select the single writer with the lower of the two arms’
worst native-relative ratios (median or p95). Repeat with fresh processes
in four balanced rounds indexed as selected writer, native, both, control.
Use the native denominator from each rotation separately.

## Six-round comparison

| Mode | Median (ms) | p95 (ms) | Median / native | p95 / native |
| --- | ---: | ---: | ---: | ---: |
| Native | 0.387 | 0.670 | 1.000 | 1.000 |
| Shared crop input, ordinary middleware settings | 0.595 | 0.761 | 1.539 | 1.137 |
| Codec selection and polling, ordinary writers | 0.490 | 0.675 | 1.268 | 1.008 |
| Transfer input only | 0.462 | 0.622 | 1.195 | 0.929 |
| Transfer output only | 0.484 | 0.812 | 1.252 | 1.213 |
| Transfer both | 0.446 | 0.788 | 1.154 | 1.177 |

All 2,160 frames passed. With writer behavior held constant, codec selection
and polling together reduced median latency by 105 µs. With those settings
held constant, transferring input saved another 28 µs at pooled median;
transferring output alone saved 6 µs. Adding output transfer to input
transfer reduced the pooled median by 16 µs but increased p95 in all six
rounds. End-to-end timings do not identify which operation caused the tail.
[Frame measurements](writer-edges.csv).

## Independent four-round confirmation

| Mode | Median (ms) | p95 (ms) | Median / native | p95 / native |
| --- | ---: | ---: | ---: | ---: |
| Native | 0.399 | 0.719 | 1.000 | 1.000 |
| Codec selection and polling, ordinary writers | 0.491 | 0.722 | 1.230 | 1.004 |
| Transfer input only | 0.463 | 0.622 | 1.159 | 0.864 |
| Transfer both | 0.433 | 0.773 | 1.084 | 1.075 |

All 960 frames passed. Transferring the input alone met the pooled 1.20×
median and p95 thresholds in both comparisons. It met both thresholds in
three of six individual screening rounds and two of four confirmation rounds.
Adding crop output transfer bought a further 30 µs at pooled median in the
confirmation, while p95 increased by 151 µs. In all ten rounds its p95
exceeded input-only p95. [Confirmation frames](writer-edges-confirmation.csv).

Prioritize explicit ownership for the input producer when integrating this
workload. The crop can consume the existing generic shared Buffer and publish
its filtered cloud through the ordinary writer. This conclusion assumes
cached codecs, direct polling and this point distribution. It does not
qualify a production publisher API. For a follow-up on the output tail,
time the crop's initial full-input-size allocation, point writes, final
resize and publish separately. Its final payload is half the size of its
initial allocation here.
