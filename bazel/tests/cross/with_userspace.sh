#!/usr/bin/env bash
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

loader="$1"
shift
[[ "$loader" = /* ]] || loader="$PWD/$loader"
library_dir="${loader%/*}"
export QEMU_LD_PREFIX="${library_dir%/usr/lib/*}"
export QEMU_CPU=max
# Set target-only loader paths: the native launcher and shell keep their own ABI.
export QEMU_SET_ENV="LD_LIBRARY_PATH=$library_dir:lib"
exec "$@"
