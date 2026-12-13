#!/usr/bin/env bash
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
runfiles_dir="${TEST_SRCDIR:-${RUNFILES_DIR:-$0.runfiles}}"
source "$runfiles_dir/bazel_tools/tools/bash/runfiles/runfiles.bash"
export RUNFILES_DIR="$runfiles_dir"
prefix="$runfiles_dir/_main"
export AMENT_PREFIX_PATH="$prefix${AMENT_PREFIX_PATH:+:$AMENT_PREFIX_PATH}"
export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
hook="$(rlocation agnocast_heaphook/libagnocast_heaphook.so '')"
export RMW_IMPLEMENTATION=rmw_agnocast
if [[ "${1:-}" == "--python" ]]; then
  shift
  # Let rules_python choose its own interpreter and prepare the venv first.
  shim="$(rlocation _main/bazel/runtime/agnocast_preload_python.py)"
  export PYTHONPATH="${shim%/*}${PYTHONPATH:+:$PYTHONPATH}"
  export AUTOWARE_AGNOCAST_HEAPHOOK="$hook"
  export RULES_PYTHON_ADDITIONAL_INTERPRETER_ARGS="-m agnocast_preload_python ${RULES_PYTHON_ADDITIONAL_INTERPRETER_ARGS:-}"
else
  export LD_PRELOAD="$hook"
fi
exec "$@"
