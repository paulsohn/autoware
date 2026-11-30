#!/bin/sh
# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
# The original threshold cases need a stable baseline; runtime_test uses real free.
set -eu
[ "$#" -eq 1 ] && [ "$1" = '-tb' ] || exit 2
printf '%s\n' \
  '               total        used        free      shared  buff/cache   available' \
  'Mem:     34359738368 17179869184 17179869184           0           0 17179869184' \
  'Swap:     8589934592           0  8589934592' \
  'Total:   42949672960 17179869184 25769803776'
