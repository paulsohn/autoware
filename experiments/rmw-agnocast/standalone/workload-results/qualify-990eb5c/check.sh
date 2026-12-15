set -eu
source build/early/generic/full-990eb5c/host.sh
bash "$f/build-runtime.sh" --stripped bash -ec '
arm=b
source build/early/generic/select-wait/env.sh
cd /ws/build/early/generic/qualify-990eb5c
for variant;do
 mkdir /tmp/$variant
 cp $variant.so /tmp/$variant/librmw_agnocast.so
 echo "variant $variant"
 export PATH_BENCH_EXPECT_RMW=/tmp/$variant/librmw_agnocast.so
 LD_PRELOAD=$AGNOCAST_HOOK LD_LIBRARY_PATH=/tmp/$variant:$LD_LIBRARY_PATH python3 burst.py
 LD_PRELOAD=$AGNOCAST_HOOK LD_LIBRARY_PATH=/tmp/$variant:$LD_LIBRARY_PATH python3 retire.py reader
done
' bash "$@"
