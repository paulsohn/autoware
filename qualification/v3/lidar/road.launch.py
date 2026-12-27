"""Change only placement and the internal crop-to-sync route."""
import os
from launch import LaunchDescription
from launch.actions import ExecuteProcess


def generate_launch_description():
    arm = os.environ["BENCH_ARM"]
    ipc = os.environ["LOCAL_IPC"] == "yes"
    env = dict(PIPELINE_DIR="/logs", ROAD_PROCESS="1", GROUPS_COUNT="120",
               BENCH_TYPED_INPUT="1", BENCH_BUFFER="cpu", SYNC_BYTE_INPUT="1",
               LD_LIBRARY_PATH="/ws/install/universe_sync_benchmark/lib:"
               "/ws/install/universe_crop_benchmark/lib:" + os.environ["LD_LIBRARY_PATH"])
    if arm in ("native", "coupled"):
        assert not ipc
        env.update(ENABLE_AGNOCAST="1",
                   LD_PRELOAD="/ws/install/agnocastlib/lib/libagnocast_heaphook.so")
    if arm == "p5":
        env["CROP_VIEW"] = "1"
        if not ipc:
            env["SYNC_VIEW_INPUT"] = "1"
    if ipc:
        env["USE_IPC"] = "1"
    return LaunchDescription([ExecuteProcess(
        cmd=["/trial/lidar_matrix/bin/runner", "process"], additional_env=env, output="screen")])
