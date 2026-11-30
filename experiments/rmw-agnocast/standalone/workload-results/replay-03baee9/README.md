# Agent-free four-stack replay on the laptop

The full Docker/colcon replay completed all 276 scheduled timed launches with zero reported failures. All six component churn launches passed, as did ownership, stock ROS and functional checks. Each of eight sustained runs verified 600 recorded sequences and source timestamps. Minimum sampled host MemAvailable was 7,175 MiB. The loaded Agnocast 2.4.1 module reported srcversion 34573590EB9B33A337CB03B.

The experiment at b81e80356 and standalone subject at 03baee9 have identical Git trees for all seven shared packages. The harness built the five middleware packages in Release with one colcon worker and kept the existing workload executables. The native control uses the native API and bundled CIE with the synchronized agent-free library. The standalone arm uses the Cyclone-free prefix and standalone CIE where specified by the fixture. Cyclone DDS and Zenoh retain the historical executor configurations.

## End-to-end latency

Each cell gives pooled steady-state median / p95 in milliseconds. Ratios use native measurements from the same run. Both Path batches are shown to make repeat variation visible.

| Workload | Native | Standalone | Cyclone DDS | Zenoh | Standalone/native |
|---|---:|---:|---:|---:|---:|
| path10hz payload | 0.043 / 0.065 | 0.066 / 0.099 | 0.195 / 0.282 | 0.229 / 0.343 | 1.51× / 1.53× |
| path-repeat10hz payload | 0.042 / 0.064 | 0.057 / 0.087 | 0.196 / 0.303 | 0.203 / 0.291 | 1.34× / 1.37× |
| path50hz payload | 0.035 / 0.053 | 0.045 / 0.087 | 0.107 / 0.198 | 0.130 / 0.384 | 1.31× / 1.63× |
| path-repeat50hz payload | 0.032 / 0.041 | 0.041 / 0.070 | 0.112 / 0.190 | 0.145 / 0.216 | 1.29× / 1.71× |
| crop10 payload | 0.351 / 0.562 | 0.437 / 0.711 | 1.162 / 1.452 | 1.007 / 1.215 | 1.25× / 1.26× |
| crop50 payload | 0.305 / 0.560 | 0.371 / 0.577 | 1.089 / 1.483 | 0.842 / 1.092 | 1.22× / 1.03× |
| branched10 payload | 0.565 / 0.859 | 0.629 / 0.877 | 1.711 / 2.084 | 1.456 / 1.758 | 1.11× / 1.02× |
| branched50 payload | 0.556 / 0.813 | 0.593 / 0.867 | 1.542 / 1.750 | 1.334 / 1.682 | 1.07× / 1.07× |
| nominal full | 2.554 / 3.531 | 2.584 / 3.298 | 2.556 / 3.199 | 2.570 / 2.779 | 1.01× / 0.93× |
| double full | 2.466 / 3.285 | 2.577 / 3.217 | 2.777 / 3.135 | 2.242 / 2.810 | 1.04× / 0.98× |
| sustained full | 4.349 / 5.115 | 4.573 / 5.504 | 5.552 / 6.832 | 5.363 / 6.445 | 1.05× / 1.08× |
| sustained partial | 43.519 / 44.272 | 43.290 / 43.940 | 44.454 / 45.287 | 44.467 / 45.168 | 0.99× / 0.99× |

The complete three-LiDAR and sustained tracker paths were within the 1.2× milestone on this run. Small Path messages and the straight 10 Hz crop still exceeded it. A whole-suite replay cannot isolate a latency change caused by removing the discovery agent.

## Reproduce

From the provisioned experiment checkout at b81e80356, select a new output directory and run the following command. The raw logs for this replay are under build/replay-sync-agent-free.

```bash
bash experiments/rmw-agnocast/standalone/benchmark.sh full build/replay-agent-free-repeat ../rmw_agnocast 03baee9
```

See [comparison.csv](comparison.csv) for all timing rows, including ratios to the historical baseline, and [launches.csv](launches.csv) for per-launch counts and resource measurements.
