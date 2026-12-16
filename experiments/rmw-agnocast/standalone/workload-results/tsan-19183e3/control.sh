set -eu
source build/early/generic/full-990eb5c/host.sh
bash build/early/runtime.sh --stripped python3 build/early/generic/tsan-19183e3/control.py
