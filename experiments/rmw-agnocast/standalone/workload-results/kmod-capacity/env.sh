x=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export PATH="$x/tools/usr/bin:$PATH" BISON_PKGDATADIR="$x/tools/usr/share/bison"
export C_INCLUDE_PATH="$x/tools/usr/include" LIBRARY_PATH="$x/tools/usr/lib/x86_64-linux-gnu"
export KBUILD_BUILD_USER=agnocast KBUILD_BUILD_HOST=local
