set -e
export HOME=/tmp XML_CATALOG_FILES=/schemas/catalog.xml RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
export CC=clang-21 CXX=clang++-21 CXXFLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15
export MAKEFLAGS=-j1 CMAKE_BUILD_PARALLEL_LEVEL=1 PYTHON_CPU_COUNT=1 OPENBLAS_NUM_THREADS=1
source /opt/ros/lyrical/setup.bash
here=/repo/experiments/rmw-agnocast/composition
build() {
  colcon build --executor sequential --build-base "$1/build" --install-base "$1/install" "${@:2}" --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5
}
case $1 in
build)
  build native --base-paths agnocast* --packages-up-to agnocast_components
  build ros --base-paths src /repo/src/callback_isolated_executor --packages-up-to rmw_agnocast callback_isolated_executor
  ;;
probe)
  export ENABLE_AGNOCAST=0
  if [[ $2 == native ]]; then export ENABLE_AGNOCAST=1; fi
  source "$2/install/local_setup.bash"
  build "$2" --base-paths "$here/probe"
  ;;
check)
  prefix=ros
  if [[ $2 == native ]]; then prefix=native; fi
  source "$prefix/install/local_setup.bash"
  export ROS_DOMAIN_ID=87 AGNOCAST_NO_DISCOVERY_AGENT=1 AGNOCAST_BRIDGE_MODE=OFF
  case $2 in
    native) export ENABLE_AGNOCAST=1;;
    agnocast)
      source /repo/experiments/rmw-agnocast/audit-pilot2/require-pilot.sh ros
      export RMW_IMPLEMENTATION=rmw_agnocast LD_PRELOAD=/hook/libagnocast_heaphook.so;;
    cyclone) ;;
    zenoh) export RMW_IMPLEMENTATION=rmw_zenoh_cpp;;
    *) exit 2;;
  esac
  exec python3 -u "$here/check.py" "${@:2}"
  ;;
shell) shift; exec "$@";;
*) exit 2;;
esac
