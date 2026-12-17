set -eu
o=build/composition/dec
for i in "$@";do
 for hz in 10 50;do
 for net in rmw_cyclonedds_cpp rmw_zenoh_cpp;do
 for pair in export-0 export-1 import-0; do
   tag=g-$net-${pair%-*}-$hz-${pair#*-}-$i
   echo "$(date -Is) $tag"
   bash "$o/wrapper" shell bash -ec '
     source disclosure/install/local_setup.bash
     source candidate/install/local_setup.bash
     source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh candidate
     export ROS_DOMAIN_ID=87
     python3 /repo/experiments/rmw-agnocast/qualification-dec/gateway.py test "$@"
   ' bash "$net" "${pair%-*}" "$hz" "${pair#*-}" "$i" >"$o/$tag.log" 2>&1 || tail -10 "$o/$tag.log"
 done
 done
 if [[ $i == 0 ]];then break;fi
 done
done
