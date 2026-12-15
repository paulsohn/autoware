set -eu
f=build/early/generic/qualify-990eb5c
export BENCH_ARM=$1 BENCH_SUBJECT=stage-c BENCH_WIRE=option-b
opts=()
if [[ $1 == cpp ]]; then opts=(--stripped); fi
bash "build/early/generic/full-990eb5c/road-runtime.sh" "${opts[@]}" timeout -k 4 40 bash -ec '
export BENCH_HEAPHOOK=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
mode=$1
args=(--typed-input --standalone-cie /ws/build/agnocast-lyrical/clang-obj/universe_crop_benchmark/crop_standalone_cie)
if [[ $mode == cpp ]];then
 source build/early/generic/full-990eb5c/road-env.sh
 export ROS_DISABLE_LOANED_MESSAGES=0
 mode=standalone
else
 source build/agnocast-lyrical/install/local_setup.bash
 if [[ $mode == native ]];then
  source build/universe-pipeline-native/install/local_setup.bash
  args=()
  mode=agnocast
 fi
 source build/standalone/o3-install/local_setup.bash
 source build/standalone/release-path/install/local_setup.bash
 source build/standalone/release-cie/install/local_setup.bash
fi
if [[ $3 == branched ]];then args+=(--branched);fi
python3 build/early/generic/full-990eb5c/run_case.py "$mode" "$2.csv" --period-ms "$((1000/$4))" --resources "$2-resources.csv" "${args[@]}"
:
' bash "$1" "$f/crop/native-loan-$2-$3-$4" "$2" "$3"
