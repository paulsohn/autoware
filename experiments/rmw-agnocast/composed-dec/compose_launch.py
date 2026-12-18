"""Compose only the three crop components and the concatenator."""
import os
from pathlib import Path
from launch.actions import ExecuteProcess

def pipeline(crop_args, config, road):
    root=Path('/ws/build/early/generic/compose18')
    arm=os.environ['BENCH_VARIANT']
    layout=os.environ['BENCH_LAYOUT']
    binary=arm if arm in ('native','candidate') else 'network'
    env=dict(BENCH_OUT='/dev/null',BENCH_TAP='/dev/null',SYNC_SHORT_WAIT='1',
             SYNC_BYTE_INPUT='1',ENABLE_AGNOCAST='0',BENCH_BUFFER='cpu')
    if arm=='native':
        env.update(ENABLE_AGNOCAST='1',LD_PRELOAD='/ws/build/migration-guide/packaged-hook-check/libagnocast_heaphook.so',
            AGNOCAST_BRIDGE_MODE='OFF',AGNOCAST_NO_DISCOVERY_AGENT='1')
    else:
        env.update(BENCH_TYPED_INPUT='1')
    if arm in ('cyclone','zenoh'):
        env['LD_LIBRARY_PATH']='/ws/build/agnocast-lyrical/install/universe_crop_benchmark/lib:'+os.environ['LD_LIBRARY_PATH']
    if layout=='ipc':env['BENCH_IPC']='1'
    if os.environ['BENCH_OWN']=='view':env.update(AGNOCAST_RMW_HOST_VIEW='1',SYNC_VIEW_INPUT='1')
    parts=[]
    for arg in crop_args:
        if arg=='--crop':parts.append(['--part','crop'])
        else:parts[-1].append(arg)
    sync=['--part','sync','--ros-args','--params-file',str(config/'concatenate_and_time_sync_node.param.yaml'),
          '-p','input_topics:=[/sync/left,/sync/right,/sync/top]','-p','is_motion_compensated:=false',
          '-p','publish_synchronized_pointcloud:=false','-p','timeout_sec:='+('0.08' if road else '0.04')]
    if road:
        sync+=['-p','matching_strategy.type:=advanced','-p','matching_strategy.lidar_timestamp_offsets:=[0.0,0.0,0.0]',
               '-p','matching_strategy.lidar_timestamp_noise_window:=[0.001,0.001,0.001]']
    parts.append(sync)
    groups=parts if layout=='sep' else [sum(parts,[])]
    return [ExecuteProcess(cmd=[str(root/binary/'install/graph_host/bin/host'),*args],additional_env=env,output='screen') for args in groups]
