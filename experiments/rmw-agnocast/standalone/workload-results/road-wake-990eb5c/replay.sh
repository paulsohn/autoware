# Run from the prepared colcon fixture checkout, using a fresh scratch directory.
set -eu
d=build/early/generic/road-wake-990eb5c
bash "$d/setup.sh"
bash "$d/run.sh" probe:all1:all probe:off1:off
bash "$d/run.sh" probe:edge1:/output probe:cluster1:/input probe:cluster2:/input \
  probe:edge2:/output probe:off2:off probe:all2:all
bash "$d/solo.sh"
bash "$d/verify.sh"
cd "$d"
python3 summary.py
python3 counts.py
python3 winners.py
python3 crop_stats.py
python3 compare.py
python3 stages.py
