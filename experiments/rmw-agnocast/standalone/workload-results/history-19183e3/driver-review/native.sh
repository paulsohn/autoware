set -e
export CC=/usr/bin/clang-21 CXX=/usr/bin/clang++-21 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp XML_CATALOG_FILES=/ws/build/agnocast-lyrical/catalog.xml
source build/agnocast-lyrical/install/local_setup.bash
v=build/early/generic/life-19183e3
export MAKEFLAGS=-j1 CMAKE_BUILD_PARALLEL_LEVEL=1
colcon --log-base "$v/log" build --executor sequential --paths "$v/native" --build-base "$v/nativeobj" --install-base "$v/nativeinstall" --cmake-args -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=--gcc-install-dir=/usr/lib/gcc/x86_64-linux-gnu/15 -DCMAKE_POLICY_VERSION_MINIMUM=3.5
bin=$v/nativeinstall/loan_reliability/bin/check
ldd "$bin" >"$v/nativedeps"
grep libagnocast "$v/nativedeps"
mkdir -p "$v/nativelib"
awk '$2=="=>" && $3~/^\// {print $3}' "$v/nativedeps" |sort -u|xargs cp -Lt "$v/nativelib/"
dds=/opt/ros/lyrical/lib/librmw_cyclonedds_cpp.so
cp -L "$dds" "$v/nativelib/"
ldd "$dds" |awk '$2=="=>" && $3~/^\// {print $3}'|sort -u|xargs cp -Lt "$v/nativelib/"
