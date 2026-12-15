set -eu
g=build/early/generic
h=$g/qualify-990eb5c
d=$g/road-wake-990eb5c
(cd "$d"; python3 solo.py)
bash "$d/build.sh" soloprobe
bash "$d/run.sh" soloprobe:solo1:all
test -s "$d/road/cpp-coarse-solo1/readers.csv"
cp "$h/rmw_agnocast/src/"{reader,transport}.cpp "$d/rmw_agnocast/src/"
bash "$d/build.sh" solo
cp "$h/base.so" "$d/base.so"
mkdir "$d/crop" "$d/traces"
sed 's/qualify-990eb5c/road-wake-990eb5c/g' "$h/run.sh" > "$d/crop.sh"
cp "$d/solo.so" "$d/probesolo.so"
bash "$d/crop.sh" probesolo:loan:10:1 probesolo:loan:50:1
