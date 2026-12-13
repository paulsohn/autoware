#!/usr/bin/env bash
# Prepare a disposable overlay, with no writes to the installed ROS headers.
set -euo pipefail
here=$(realpath "$(dirname "$0")")
out=$(realpath -m "${1:?fresh directory outside src}")
mkdir "$out"
mkdir "$out/rmw_agnocast"
git -C "$(git -C "$here" rev-parse --show-toplevel)" archive fcd53663f:src/rmw_agnocast | tar -x -C "$out/rmw_agnocast"
mkdir -p "$out/include/rosidl_buffer" "$out/include/rclcpp" "$out/buffer-only"
cp "${BUFFER_INCLUDE:?path containing rosidl_buffer}/rosidl_buffer/buffer.hpp" "$out/include/rosidl_buffer/"
cp "${RCLCPP_INCLUDE:?path containing rclcpp}/rclcpp/subscription_options.hpp" "$out/include/rclcpp/"
patch -d "$out/include" -p1 < "$here/buffer.patch"
patch -d "$out/include" -p1 < "$here/rclcpp.patch"
patch -d "$out/rmw_agnocast" -p1 < "$here/fixture.patch"
ln -s ../include/rosidl_buffer "$out/buffer-only/rosidl_buffer"
cp "$here"/{alias.cpp,probe.cpp,run.sh} "$out/"
cp "$here/probe.cmake" "$out/CMakeLists.txt"
