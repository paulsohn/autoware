# Composition results

Each cell shows median / p95 latency in milliseconds, aggregated across two runs by taking the median of each statistic. A single pass is marked 1/2. Failed runs contribute no timing. See [delivery checks](checks.csv) and [failures](failures.csv).

## straight10

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
sink | Native Agnocast | 0.336 / 0.547 | 0.343 / 0.550 | —
sink | rmw_agnocast | 0.525 / 0.676 | 0.525 / 0.664 | 0.402 / 0.467
sink | rmw_agnocast with views | 0.485 / 0.591 | 0.473 / 0.641 | —
sink | Cyclone DDS | 0.984 / 1.136 | 0.422 / 0.501 | 0.340 / 0.407
sink | Zenoh | 1.073 / 1.285 | 0.569 / 0.664 | 0.336 / 0.410

## straight50

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
sink | Native Agnocast | 0.321 / 0.534 | 0.310 / 0.501 | —
sink | rmw_agnocast | 0.412 / 0.547 | 0.333 / 0.448 | 0.318 / 0.373
sink | rmw_agnocast with views | 0.381 / 0.505 | 0.371 / 0.440 | —
sink | Cyclone DDS | 0.919 / 1.192 | 0.388 / 0.532 | 0.274 / 0.375
sink | Zenoh | 0.820 / 1.107 | 0.400 / 0.533 | 0.265 / 0.353

## branch10

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
sink | Native Agnocast | 0.619 / 0.920 | 0.597 / 0.768 | —
sink | rmw_agnocast | 0.800 / 0.943 | 0.768 / 0.917 | 0.642 / 0.724
sink | rmw_agnocast with views | 0.704 / 0.925 | 0.713 / 0.945 | —
sink | Cyclone DDS | 1.517 / 1.825 | 0.715 / 0.818 | 0.525 / 0.604
sink | Zenoh | 1.565 / 1.756 | 0.818 / 0.943 | 0.527 / 0.647
tap | Native Agnocast | 0.392 / 0.569 | 0.367 / 0.458 | —
tap | rmw_agnocast | 0.531 / 0.640 | 0.491 / 0.663 | 0.408 / 0.465
tap | rmw_agnocast with views | 0.447 / 0.562 | 0.456 / 0.608 | —
tap | Cyclone DDS | 1.126 / 1.288 | 0.483 / 0.581 | 0.332 / 0.391
tap | Zenoh | 1.050 / 1.200 | 0.494 / 0.630 | 0.309 / 0.405

## branch50

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
sink | Native Agnocast | 0.521 / 0.876 | 0.538 / 0.689 | —
sink | rmw_agnocast | 0.598 / 0.722 | 0.579 / 0.741 | 0.530 / 0.668
sink | rmw_agnocast with views | 0.569 / 0.705 | 0.626 / 0.815 | —
sink | Cyclone DDS | 1.446 / 1.663 | 0.576 / 0.694 | 0.449 / 0.583
sink | Zenoh | 1.211 / 1.419 | 0.637 / 0.812 | 0.482 / 0.567
tap | Native Agnocast | 0.321 / 0.565 | 0.349 / 0.453 | —
tap | rmw_agnocast | 0.387 / 0.512 | 0.399 / 0.503 | 0.315 / 0.397
tap | rmw_agnocast with views | 0.361 / 0.447 | 0.422 / 0.584 | —
tap | Cyclone DDS | 1.006 / 1.158 | 0.348 / 0.466 | 0.275 / 0.380
tap | Zenoh | 0.859 / 1.052 | 0.366 / 0.471 | 0.291 / 0.352

## nominal

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
full | Native Agnocast | 2.671 / 3.171 | 2.492 / 3.106 | —
full | rmw_agnocast | 3.022 / 3.593 | 2.747 / 3.289 | 2.716 / 3.153
full | rmw_agnocast with views | 3.043 / 3.522 | 2.745 / 3.351 | —
full | Cyclone DDS | 2.959 / 3.320 | 2.631 / 2.965 | 2.444 / 2.807
full | Zenoh | 2.451 / 2.811 | 2.322 / 2.646 | 2.116 / 2.462
partial | Native Agnocast | 41.761 / 42.432 | 41.968 / 42.215 | —
partial | rmw_agnocast | 41.798 / 42.215 | 41.814 / 42.228 | 41.696 / 41.996
partial | rmw_agnocast with views | 41.796 / 42.127 | 41.833 / 42.370 | —
partial | Cyclone DDS | 42.019 / 42.348 | 41.928 / 42.027 | 41.787 / 41.972
partial | Zenoh | 42.050 / 42.265 | 41.769 / 41.901 | 41.758 / 41.875

## double

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
full | Native Agnocast | 2.618 / 3.245 | 2.363 / 2.794 | —
full | rmw_agnocast | 3.093 / 3.423 | 2.683 / 3.054 | 2.573 / 3.079
full | rmw_agnocast with views | 2.974 / 3.404 | 2.805 / 3.270 | —
full | Cyclone DDS | 2.964 / 3.358 | 2.446 / 2.907 | 2.318 / 2.669
full | Zenoh | 2.304 / 2.698 | 2.173 / 2.637 | 2.100 / 2.261
partial | Native Agnocast | 41.864 / 42.360 | 41.819 / 42.098 | —
partial | rmw_agnocast | 41.705 / 42.345 | 41.585 / 42.017 | 41.655 / 42.008
partial | rmw_agnocast with views | 41.772 / 42.048 | 41.704 / 42.198 | —
partial | Cyclone DDS | 41.990 / 42.251 | 41.773 / 42.114 | 41.679 / 41.866
partial | Zenoh | 41.856 / 42.194 | 41.754 / 42.021 | 41.632 / 42.106

## record

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
full | Native Agnocast | 2.701 / 3.223 | 2.370 / 2.968 | —
full | rmw_agnocast | 3.044 / 3.497 | 2.883 / 3.398 | 2.269 / 2.921
full | rmw_agnocast with views | 2.666 / 3.476 | 2.627 / 3.323 | —
full | Cyclone DDS | 2.730 / 3.198 | 2.359 / 2.800 | 2.573 / 3.032
full | Zenoh | 2.591 / 2.877 | 2.336 / 2.767 | 2.140 / 2.372
partial | Native Agnocast | 41.789 / 42.363 | 42.111 / 42.447 | —
partial | rmw_agnocast | 41.719 / 42.248 | 41.835 / 42.317 | 41.602 / 41.924
partial | rmw_agnocast with views | 41.831 / 42.156 | 41.766 / 42.211 | —
partial | Cyclone DDS | 42.098 / 42.390 | 41.906 / 42.245 | 41.796 / 42.039
partial | Zenoh | 42.081 / 42.363 | 41.879 / 42.261 | 41.782 / 41.992

## sustained

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
full | Native Agnocast | 4.214 / 5.066 | 4.449 / 5.208 | —
full | rmw_agnocast | 4.329 / 5.212 | 4.454 / 5.286 | 4.355 / 5.157
full | rmw_agnocast with views | 4.304 / 5.235 | 4.223 / 5.054 | —
full | Cyclone DDS | 6.084 / 6.778 | 5.857 / 6.459 | 5.951 / 6.643
full | Zenoh | 5.127 / 5.835 | 5.312 / 6.009 | 5.179 / 5.767
partial | Native Agnocast | 43.581 / 44.411 | 43.708 / 44.640 | —
partial | rmw_agnocast | 43.359 / 43.969 | 43.494 / 44.157 | 43.571 / 44.105
partial | rmw_agnocast with views | 43.375 / 43.989 | 43.491 / 44.062 | —
partial | Cyclone DDS | 44.886 / 45.511 | 44.764 / 45.368 | 44.440 / 44.997
partial | Zenoh | 44.537 / 45.091 | 44.463 / 45.009 | 44.625 / 45.162

## fine

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
tracker | Native Agnocast | 55.054 / 77.563 | 55.972 / 77.986 | —
tracker | rmw_agnocast | 54.821 / 80.109 | 55.199 / 79.364 | 56.116 / 79.656
tracker | rmw_agnocast with views | 55.050 / 78.807 | 54.433 / 77.594 | —
tracker | Cyclone DDS | Failed 2/2 | Failed 2/2 | 60.710 / 84.080 (1/2)
tracker | Zenoh | 58.161 / 81.974 | 59.217 / 80.955 | 57.219 / 80.125
cloud | Native Agnocast | 7.266 / 10.130 | 7.594 / 10.023 | —
cloud | rmw_agnocast | 7.224 / 12.348 | 6.198 / 11.148 | 7.356 / 10.296
cloud | rmw_agnocast with views | 6.317 / 10.759 | 6.857 / 9.546 | —
cloud | Cyclone DDS | Failed 2/2 | Failed 2/2 | 12.193 / 15.178 (1/2)
cloud | Zenoh | 9.593 / 12.763 | 9.947 / 12.653 | 8.627 / 10.931
cluster | Native Agnocast | 52.117 / 74.529 | 53.012 / 75.176 | —
cluster | rmw_agnocast | 51.920 / 77.041 | 52.323 / 75.775 | 53.251 / 76.515
cluster | rmw_agnocast with views | 52.084 / 75.316 | 51.594 / 74.665 | —
cluster | Cyclone DDS | Failed 2/2 | Failed 2/2 | 57.603 / 80.730 (1/2)
cluster | Zenoh | 55.118 / 78.782 | 56.169 / 77.331 | 54.198 / 76.823
view | Native Agnocast | 2.069 / 3.831 | 2.068 / 3.373 | —
view | rmw_agnocast | 2.582 / 5.820 | 2.580 / 6.100 | 2.407 / 4.590
view | rmw_agnocast with views | 2.305 / 4.385 | 2.193 / 3.736 | —
view | Cyclone DDS | Failed 2/2 | Failed 2/2 | 5.651 / 8.078 (1/2)
view | Zenoh | 6.090 / 7.367 | 5.470 / 6.976 | 5.212 / 6.465
copy | Native Agnocast | 2.162 / 3.948 | 2.171 / 3.556 | —
copy | rmw_agnocast | 2.700 / 6.061 | 2.706 / 6.742 | 2.527 / 5.132
copy | rmw_agnocast with views | 2.400 / 5.331 | 2.283 / 4.248 | —
copy | Cyclone DDS | Failed 2/2 | Failed 2/2 | 5.743 / 8.438 (1/2)
copy | Zenoh | 6.130 / 7.422 | 5.508 / 7.023 | 5.252 / 6.511

## coarse

Stage | Stack | Separate processes | Composed, IPC off | Composed, IPC on
---|---|---:|---:|---:
tracker | Native Agnocast | 25.296 / 31.086 (1/2) | 27.122 / 35.327 | —
tracker | rmw_agnocast | 27.053 / 36.760 | 26.332 / 35.735 | 26.160 / 33.014
tracker | rmw_agnocast with views | 25.369 / 32.933 | 25.914 / 33.426 | —
tracker | Cyclone DDS | Failed 2/2 | Failed 2/2 | 29.462 / 36.219 (1/2)
tracker | Zenoh | 26.208 / 33.330 | 28.414 / 35.632 | 28.300 / 35.409
cloud | Native Agnocast | 8.240 / 11.033 (1/2) | 8.894 / 12.221 | —
cloud | rmw_agnocast | 9.575 / 15.904 | 7.104 / 12.716 | 7.125 / 11.280
cloud | rmw_agnocast with views | 6.764 / 10.898 | 6.738 / 10.711 | —
cloud | Cyclone DDS | Failed 2/2 | Failed 2/2 | 13.682 / 17.783 (1/2)
cloud | Zenoh | 9.868 / 12.649 | 10.479 / 13.359 | 9.715 / 12.697
cluster | Native Agnocast | 22.060 / 28.000 (1/2) | 23.898 / 31.388 | —
cluster | rmw_agnocast | 23.916 / 33.253 | 22.947 / 31.560 | 22.839 / 29.304
cluster | rmw_agnocast with views | 22.114 / 29.097 | 22.538 / 29.680 | —
cluster | Cyclone DDS | Failed 2/2 | Failed 2/2 | 26.535 / 33.049 (1/2)
cluster | Zenoh | 23.217 / 30.026 | 25.350 / 31.742 | 24.932 / 31.667
view | Native Agnocast | 2.293 / 3.926 (1/2) | 2.381 / 3.620 | —
view | rmw_agnocast | 2.923 / 6.634 | 2.945 / 7.025 | 2.903 / 5.884
view | rmw_agnocast with views | 2.653 / 4.741 | 2.629 / 4.526 | —
view | Cyclone DDS | Failed 2/2 | Failed 2/2 | 6.267 / 9.015 (1/2)
view | Zenoh | 6.427 / 8.355 | 6.554 / 8.095 | 5.830 / 7.340
copy | Native Agnocast | 2.405 / 4.097 (1/2) | 2.476 / 3.790 | —
copy | rmw_agnocast | 3.055 / 7.185 | 3.090 / 7.922 | 3.006 / 6.644
copy | rmw_agnocast with views | 2.761 / 5.646 | 2.756 / 5.264 | —
copy | Cyclone DDS | Failed 2/2 | Failed 2/2 | 6.458 / 9.243 (1/2)
copy | Zenoh | 6.487 / 8.414 | 6.619 / 8.152 | 5.888 / 7.392
