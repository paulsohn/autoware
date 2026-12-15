set -eu
source "$(dirname "$0")/env.sh"
cd "$x/linux-6.12"
d=drivers/agnocast
mkdir -p "$d/agnocast_kunit"
cp "$x/$1/agnocast_kmod/"*.{c,h} "$d"
cp "$x/$1/agnocast_kmod/agnocast_kunit/"*.{c,h,inc} "$d/agnocast_kunit"
cp "$x/$1/.github/kunit/Kbuild" "$d/Makefile"
cp "$x/$1/.github/kunit/rt_console_flush.c" "$d"
grep -q ' += agnocast/' drivers/Makefile || echo 'obj-$(CONFIG_KUNIT) += agnocast/' >>drivers/Makefile
shift
./tools/testing/kunit/kunit.py run --build_dir="$x/out" --arch=x86_64 --jobs=6 --kunitconfig="$x/config" "$@" 'agnocast*'
