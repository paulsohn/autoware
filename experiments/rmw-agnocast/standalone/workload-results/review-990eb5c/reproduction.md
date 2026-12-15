# Replay on the Lyrical benchmark host

These are scripts for the existing colcon workspace. They reuse the
[qualification](../qualify-990eb5c/README.md) scratch package and its probes,
the native road recording and the [executor fixtures](../executors-990eb5c/README.md).
They need the prepared generic build directories including full-990eb5c,
select-wait, branch-990eb5c, portable-loans.Toisjj3b and executors-990eb5c,
the Lyrical Docker runtime, matching Agnocast hook and loaded 2.4.1 driver.
Use an empty review directory. The scratch copy of the earlier candidate
must already exist in qualify-990eb5c. No driver or clock changes are required.

From the benchmark worktree, with the review files in the transport worktree,
run the following commands once. The runner deliberately reproduces the first
failure before editing and building its own corrected copy with colcon,
Clang 21 and Release optimization. It checks the original exit code and
diagnostic. Logs and result tables stay under the scratch directory.

```bash
cd ~/workspace/autoware-buffer-clean
source_dir=../autoware-rmw-transport/experiments/rmw-agnocast/standalone/workload-results/review-990eb5c
review=build/early/generic/review-990eb5c
mkdir "$review"
cp "$source_dir/"{*.sh,*.py,limits.cpp} "$review/"
bash "$review/replay.sh"
```

For the first run the stages were invoked separately. The wrapper collects
those commands and was syntax checked. The compilation probes are separate
from the patch. The two .so files copied by setup.sh identify the two
original builds. regression.sh installs and copies the new library as
fixed.so. The executor matrix checks the loaded library, and the road
harness compares it against the requested file before replay.
