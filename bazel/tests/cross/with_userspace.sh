#!/usr/bin/env bash
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

loader="$1"
shift
[[ "$loader" = /* ]] || loader="$PWD/$loader"
export QEMU_LD_PREFIX="${loader%/usr/lib/aarch64-linux-gnu/ld-linux-aarch64.so.1}"
export QEMU_CPU=max
# Set target-only loader paths: the native launcher and shell keep their own ABI.
export QEMU_SET_ENV="LD_LIBRARY_PATH=$QEMU_LD_PREFIX/usr/lib/aarch64-linux-gnu:lib"
exec "$@"
