set -eu
f=build/early/generic/compose18
export LYRICAL_ROOT=$(cat build/agnocast-lyrical/universe-root) BUFFER_BENCHMARK_ENGINE=docker
export BENCH_VARIANT=$1 BENCH_TAG=$2 BENCH_MIN_PROCS=1 BENCH_ARM=$1
opts=()
if [[ $1 == candidate ]];then opts=(--stripped);export BENCH_ARM=cpp;fi
bash "$f/runtime.sh" "${opts[@]}" timeout -k 8 65 bash "$f/inside.sh" "$3" "$4" "$5"
