set -eu
g=build/early/generic
h=$g/qualify-990eb5c
d=$g/road-wake-990eb5c
chmod g+w "$d"
mkdir "$d/road"
chmod g+w "$d/road"
cp -r "$h/rmw_agnocast" "$d/"
sed -i '/^ament_package()/q' "$d/rmw_agnocast/CMakeLists.txt"
sed 's/qualify-990eb5c/road-wake-990eb5c/g' "$h/build.sh" > "$d/build.sh"
(cd "$d"; python3 probe.py)
bash "$d/build.sh" probe
