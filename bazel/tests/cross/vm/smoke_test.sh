#!/bin/bash
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
[[ "$(uname -m)" = aarch64 ]]
[[ "$#" = 1 ]]
[[ "$1" = 'argument with spaces' ]]
[[ "$VM_SMOKE_VALUE" = 'value with spaces' ]]
input=bazel/tests/cross/vm/readonly_input.txt
[[ "$(cat "$input")" = 'Declared read-only VM input.' ]]
if touch "${input%/*}/unexpected-write-$$"; then
  echo 'VM input share accepted a write' >&2
  exit 1
fi
/bin/bash -c 'printf "native ARM child\n"' > "$TEST_TMPDIR/child-result"
[[ "$(cat "$TEST_TMPDIR/child-result")" = 'native ARM child' ]]
[[ -r /proc/self/maps ]]
echo 'ARM VM preserves arguments, environment, cwd, read-only inputs and writable test state'
