#!/usr/bin/env bash
# Inside the stripped Lyrical runtime after building the ROS-only application overlay.
set -e
source "$(dirname "$0")/environment.sh"
export RMW_IMPLEMENTATION=rmw_agnocast ROS_DOMAIN_ID=173
export LD_PRELOAD=/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so
timeout -k 8 65 python3 experiments/rmw-agnocast/dynamic-graph.py standalone "$1"
