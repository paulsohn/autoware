#!/usr/bin/env bash
# Copy just the RCR source inputs for the colcon service build.
set -eu
source_dir=${1:?Pass the logging_demo 0.37.9 source directory}
target=build/road/logging_demo
mkdir -p "$target/srv"
cp -L "$source_dir"/{CMakeLists.txt,package.xml} "$target/"
cp -L "$source_dir/srv/ConfigLogger.srv" "$target/srv/"
echo "7a64b744df40f27e60a434e45064fa0dde71d27d0bb1160d2611bd202b5663e7  $target/srv/ConfigLogger.srv" | sha256sum -c -
