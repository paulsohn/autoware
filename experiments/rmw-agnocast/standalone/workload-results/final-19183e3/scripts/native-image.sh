set -eu
u=build/early/generic/final-19183e3
(
 source "$u/host.sh"
 sed 's/build --executor/build --cmake-target native_image --executor/' "$u/build.sh" >"$u/build-native.sh"
 bash build/early/generic/full-990eb5c/build-runtime.sh bash "$u/build-native.sh" >"$u/native-build.log" 2>&1
 test "$u/obj/payload_matrix/native_image" -nt "$u/initial.cpp"
 touch "$u/native-image.ok"
)
sleep 15
bash "$u/sweep.sh" native-1 native-2 > "$u/native-repeat.log" 2>&1
bash "$u/sweep.sh" cpp-1 > "$u/view-repeat.log" 2>&1
bash "$u/sweep.sh" cpp-3 native-3 native-4 cpp-4 > "$u/small-repeat.log" 2>&1
