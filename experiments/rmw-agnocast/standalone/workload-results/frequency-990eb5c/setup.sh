set -eu
g=build/early/generic
d=$g/placement-990eb5c
y=$g/frequency-990eb5c
mkdir -p "$y/road"
chmod g+w "$y/road"
cp "$d/"{base.so,full.so} "$y/"
# Reuse the exact instrumented library and driver from the placement experiment.
sed 's|placement-990eb5c|frequency-990eb5c|g; /exec python3/s|frequency-990eb5c/drive.py|placement-990eb5c/drive.py|' "$d/road.sh" > "$y/road.sh"
sed 's|placement-990eb5c|frequency-990eb5c|g' "$d/road-runtime.sh" > "$y/road-runtime.sh"
