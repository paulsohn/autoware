# Six rounds on Pilot 5 with generated storage inspection

The frozen build of 06d80e6 completed all 1,332 scheduled entries in about 137 minutes on one laptop on 27 December. All used the extended 3.0.0 driver EC5AE9753A89A370697274E, a Release build, swap off and serial containers. The matrix overlay is from experiment/p5-zenoh-shm at 5e43df0. Run bash run verify and bash run benchmark in the staged bench-06d80e6 directory. Repeating the latter preserves validated jobs and archives rejected attempts. No soak was run.

The table reports microseconds as p50/p95, taking the median of six per-run statistics. The ratio column takes the median of six paired ratios against the split native client, so dividing the displayed figures may give different numbers. Both native controls use the same driver as Pilot 5. The 1.20× target is an engineering milestone for each latency statistic. Delivery starts after preparation. Readable and private completion are different milestones. Use rounds.csv for raw block statistics and summary.csv for paired differences, CPU, grouped fan-out and other omitted cells.

| Workload | Metric | Pilot 5 | Split | Coupled | Cyclone | Zenoh | Zenoh SHM | Pilot / split |
|---|---|---|---|---|---|---|---|---|
| scalar-8-10 | delivery | 125.38/147.40 | 107.71/116.17 | 109.02/117.32 | 185.86/225.18 | 359.36/395.29 | 329.81/373.05 | 1.26/1.27 |
| imu-0-50 | delivery | 129.56/148.44 | 87.37/111.69 | 111.22/119.57 | 198.15/223.34 | 347.14/375.79 | 349.24/381.16 | 1.34/1.36 |
| path-512-10 | delivery | 137.80/152.22 | 79.06/103.06 | 81.07/97.91 | 557.98/631.46 | 451.19/492.20 | 425.11/455.55 | 1.57/1.48 |
| path-512-50 | delivery | 118.00/134.34 | 86.08/105.19 | 108.58/118.59 | 554.73/620.67 | 410.32/469.78 | 417.22/457.72 | 1.41/1.31 |
| pathShort-512-50 | delivery | 126.07/151.41 | 81.02/94.18 | 99.86/116.12 | 488.71/556.79 | 344.44/437.42 | 391.68/443.87 | 1.33/1.57 |
| path-512-50 | total | 142.61/161.00 | 103.19/122.40 | 124.88/139.87 | 574.42/641.84 | 429.09/495.11 | 440.69/478.69 | 1.42/1.34 |
| trajectory-512-50 | delivery | 117.21/149.88 | 111.33/117.60 | 86.65/99.91 | 282.78/333.37 | 394.00/440.75 | 406.99/449.02 | 1.17/1.24 |
| lane-512-50 | delivery | 120.24/136.10 | 109.05/116.86 | 96.51/115.45 | 533.00/605.53 | 462.35/510.44 | 434.02/472.82 | 1.19/1.21 |
| image-4194304-50 | delivery | 268.30/311.77 | 79.69/91.48 | 79.08/89.99 | 2685.64/2827.62 | 2075.75/2563.07 | 985.86/1061.34 | 3.26/3.40 |
| imageView-4194304-50 | delivery | 108.20/127.05 | 79.69/91.48 | 79.08/89.99 | 2685.64/2827.62 | 2075.75/2563.07 | 985.86/1061.34 | 1.37/1.42 |
| imageView-4194304-50 | total | 280.55/306.27 | 237.21/263.44 | 238.02/276.70 | 2839.57/2979.33 | 2247.09/2723.70 | 1155.96/1245.19 | 1.17/1.15 |
| cloud-cie-50-plain | separate/reader/ready | 203.14/232.26 | 73.93/95.46 | 73.74/92.28 | 816.37/904.09 | 725.79/849.08 | 474.01/538.61 | 2.66/2.47 |
| cloud-cie-50-loan | separate/reader/ready | 116.93/132.59 | 73.93/95.46 | 73.74/92.28 | 816.37/904.09 | 725.79/849.08 | 474.01/538.61 | 1.55/1.56 |
| cloud-cie-50-loan | separate/reader/copy | 166.26/190.97 | 113.24/146.91 | 113.09/144.82 | 854.50/944.46 | 747.88/874.41 | 500.26/563.66 | 1.43/1.33 |
| cloud-cie-50-group | ipc/reader/ready | 71.73/95.26 | 69.98/78.31 | 68.65/82.89 | 53.73/76.90 | 48.59/56.11 | 47.46/56.32 | 1.03/1.21 |
| cloud-cie-50-group | fanout/reader/ready | 73.37/95.34 | 72.46/101.13 | 70.86/102.07 | 57.57/78.57 | 50.15/68.41 | 50.21/56.56 | 1.00/0.98 |
| crop-straight-10 | delivery | 593.18/676.70 | 426.31/652.87 | 408.01/647.83 | 1334.39/1517.37 | 1222.94/1342.90 | 1021.82/1109.11 | 1.38/1.07 |
| crop-branched-50 | delivery | 772.97/1018.08 | 682.04/1010.17 | 687.47/1033.01 | 1852.03/2058.13 | 1378.02/1862.80 | 1460.30/1613.77 | 1.12/0.97 |
| sync-nominal | full | 3185.89/3995.88 | 2646.69/3572.97 | 2565.85/3446.69 | 3222.64/3810.17 | 3009.90/3387.20 | 2456.34/2854.78 | 1.20/1.14 |
| sync-nominal | partial | 42283.12/42805.88 | 41732.76/42474.74 | 41724.14/42397.29 | 42366.79/42785.94 | 42395.73/42755.98 | 42053.26/42395.29 | 1.01/1.01 |
| sync-fast | full | 2833.70/3590.17 | 2592.07/3556.56 | 2604.02/3502.00 | 3720.29/4133.93 | 3176.17/3990.44 | 2474.94/3031.60 | 1.05/1.00 |
| sync-regions | all | 22891.29/42643.50 | 22487.10/42478.76 | 22484.07/42392.59 | 23671.74/43200.75 | 23374.95/42989.32 | 22897.83/42237.45 | 1.02/1.01 |
| sync-pressure | all | 340361.26/582282.23 | 338519.65/579154.04 | 338659.05/578762.38 | 344844.06/587603.44 | 341010.12/583430.55 | 371608.11/613702.92 | 1.01/1.01 |
| road-fine | readable | 2458.24/6252.62 | 2180.47/5791.19 | 2197.04/5999.02 | 9398.39/11426.82 | 5356.73/6813.03 | 3965.21/6429.27 | 1.13/1.10 |
| road-fine | private | 2550.89/7039.16 | 2294.39/5939.59 | 2304.29/6177.15 | 9487.59/11537.63 | 5395.89/6852.76 | 4006.28/6478.09 | 1.11/1.21 |
| road-fine | cloud | 5587.64/9814.88 | 7208.99/10119.72 | 7327.50/10423.70 | 15149.63/17191.38 | 8446.85/9846.06 | 6574.08/9200.82 | 0.78/0.97 |
| road-fine | tracker | 51098.76/55367.18 | 52767.50/56183.35 | 52604.21/56367.03 | 60336.94/63846.62 | 53747.79/56272.28 | 51916.55/55357.10 | 0.97/0.99 |
| road-coarse | readable | 3064.31/7407.35 | 2810.78/7656.97 | 2819.67/7453.62 | 12499.62/15015.84 | 7074.07/8397.04 | 5118.23/7668.57 | 1.09/0.96 |
| road-coarse | private | 3169.69/7697.49 | 2937.93/7983.30 | 2946.21/7942.30 | 12601.43/15123.61 | 7124.74/8446.32 | 5174.01/7729.80 | 1.08/0.96 |
| road-coarse | cloud | 6971.43/12467.30 | 9318.26/13692.74 | 9275.49/13447.20 | 19873.00/22547.70 | 10696.09/12347.66 | 8241.03/11030.19 | 0.75/0.90 |
| road-coarse | tracker | 26510.52/32038.15 | 28964.12/32997.40 | 28898.76/32324.05 | 39493.99/42290.74 | 30408.42/32505.88 | 28068.01/31082.66 | 0.92/0.97 |

Pilot uses standalone CIE here. The events arm in the one-hop CSV uses EventsCBGExecutor. The grouped cloud test uses ROS intra-process communication where applicable. The extra loan and view cases compare to each control's standard path. The road fixture uses ROS after the native LiDAR handoff. The two Zenoh columns both use rmw_zenoh_cpp. The SHM configuration uses 16 MiB and still serializes dynamic ROS data. The smoke test checks receiver payload storage. Timed trials check traffic separately without tracing.

## Recorder and storage

Recorder observer delivery at 20 Hz, 1 MiB, in microseconds. Every enabled job verified its MCAP readback.

- off 2705.53/3367.63
- local 2753.07/3537.62
- cyclone 2742.98/3428.05
- zenoh 2686.72/3437.91
- zenoh_shm 2694.49/3373.78

Storage has its own summaries in storage.csv and blocks.csv. It includes ten shapes per block, 200 measured samples each. Do not treat these publisher costs as network delivery latencies.

## Rejected attempts

The first one-hop Zenoh SHM block for lane-512-50 carried 4,290,573 loopback bytes for 4,230,000 payload bytes. Repeating the entire block brought this to 134,206. The final branched crop at 10 Hz on Zenoh SHM initially carried 32,676,162 bytes versus 79,184,415 for default Zenoh. Both exceeded the 30% limit. These are transport verification failures, even though the data arrived.

Graph rounds below are zero-based. Cyclone dropped the first group before handoff on 1-coarse and 2-fine with only 358/360 crop and sync inputs each. On 3-coarse both stages counted 360 yet handoff still missed one group. On 3-fine the live graph was complete and MCAP missed index 41. On 4-fine the coupled client recorded all 120 but the live graph missed index 14. These symptoms do not isolate a cause. The first graph pass validated 666/672. Each of the six retries passed at the original settings. No Pilot 5 graph job required a retry. Failed timings are excluded. See initial.json and rejections.csv.
