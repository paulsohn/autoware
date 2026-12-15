[[ $(hostname) == agnoguest ]] || exit 2
export PYTHON_CPU_COUNT=1 ENABLE_AGNOCAST=0 OPENBLAS_NUM_THREADS=1
if [[ $2 == probe ]];then python3 /probe.py; exit;fi
echo "Starting $1 $2"
source /opt/ros/lyrical/setup.bash
g=build/early/generic
v=$g/executors-990eb5c
dir=/ws/$v/install/executor_matrix/bin
hook=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
export ROS_DOMAIN_ID=173 AGNOCAST_BRIDGE_MODE=OFF AGNOCAST_NO_DISCOVERY_AGENT=1 ROS_DISABLE_LOANED_MESSAGES=0
if [[ $2 == many || $2 == readers ]];then
 arm=a; source "$g/select-wait/env.sh"
 LD_PRELOAD="$hook" python3 "/$2.py"
 exit
fi
if [[ $2 == contracts ]];then
 arm=a; source "$g/select-wait/env.sh"
 mkdir -p /tmp/ipc /tmp/contracts
 cp "$sub/testobj/agnocastlib/CTestTestfile.cmake" /tmp/ipc/
 cp "$sub/testobj/rmw_agnocast/test/CTestTestfile.cmake" /tmp/contracts/
 LD_PRELOAD="$hook" ctest --test-dir /tmp/ipc --output-on-failure
 ctest --test-dir /tmp/contracts --output-on-failure
 LD_PRELOAD="$hook" python3 "$g/direct-990eb5c/burst.py"
 LD_PRELOAD="$hook" python3 "$g/direct-990eb5c/retire.py" reader
 exit
fi
source build/migration-guide/install/local_setup.bash
source build/standalone/o3-install/local_setup.bash
source build/standalone/release-path/install/local_setup.bash
source build/standalone/release-cie/install/local_setup.bash
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces><AllowMulticast>false</AllowMulticast></General></Domain></CycloneDDS>'
loads="50"
if [[ $2 == bench ]];then loads="50 10 pressure";fi
for mode in native rmw profile;do (
 probe=$dir/native
 executor=native-cie
 casefile=$v/case.py
 if [[ $mode != native ]];then
  probe=$dir/path
  executor=standalone-cie
  if [[ $mode == profile ]];then
   arm=b; source "$g/hint-diag/env.sh"
   d=$g/acquire-profile
   export LD_LIBRARY_PATH="/ws/$d/testinstall/agnocastlib/lib:$LD_LIBRARY_PATH"
   export EXPECT_IPC="/ws/$d/testinstall/agnocastlib/lib/libagnocast.so"
   casefile=$d/case.py
  else
   arm=a; source "$g/select-wait/env.sh"
  fi
  export EXPECT_CIE=/ws/build/standalone/release-cie/install/callback_isolated_executor/lib/libcallback_isolated_executor.so
 fi
 for load in $loads;do (
  export PATH_BENCH_HZ=$load
  if [[ $load == pressure ]];then export PATH_BENCH_HZ=50 PATH_PRESSURE=1;fi
  echo "PATH $1 $mode $load"
  python3 "$casefile" "$probe" "$hook" "$executor" "/tmp/results/$1-$mode-$load"
 ); done
);done
