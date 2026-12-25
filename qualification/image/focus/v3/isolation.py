"""Run v2 and v3 endpoints on identical ROS names in one IPC namespace."""
import os
from pathlib import Path
import subprocess
import sys
import time


def endpoint(version, role):
    import rclpy
    from sensor_msgs.msg import Image, PointCloud2
    from std_msgs.msg import String

    deadline = time.monotonic() + 15
    with rclpy.init(args=[]):
        node = rclpy.create_node(version + '_' + role)
        prefix = '/candidate/' if version == 'v2' else '/ws/install/rmw_agnocast/lib/'
        assert prefix + 'librmw_agnocast.so' in Path('/proc/self/maps').read_text()
        kinds = {'short': Image, 'long': PointCloud2, 'common': String}
        topics = {'short': '/frame', 'long': '/' + 'x'*220, 'common': '/control'}
        received = {key: [] for key in kinds}
        handles = {}

        def callback(key):
            def accept(msg):
                received[key].append(msg.data if key == 'common' else msg.header.frame_id)
            return accept

        for key, cls in kinds.items():
            if role == 'writer':
                handles[key] = node.create_publisher(cls, topics[key], 16)
            else:
                handles[key] = node.create_subscription(cls, topics[key], callback(key), 16)
        Path(version + role + '.ready').touch()
        while len(list(Path('.').glob('*.ready'))) != 4:
            assert time.monotonic() < deadline
            rclpy.spin_once(node, timeout_sec=.02)
        if role == 'writer':
            counts = {k: p.get_subscription_count() for k,p in handles.items()}
            print(f'{version} graph counts {counts}')
            for i in range(4):
                for key, cls in kinds.items():
                    msg = cls()
                    if key == 'common':
                        msg.data = version + str(i)
                    else:
                        msg.header.frame_id = version + str(i)
                        msg.data = [i, 22]
                    handles[key].publish(msg)
                time.sleep(.05)
            Path(version + '.sent').touch()
            while len(list(Path('.').glob('*.checked'))) < 2:
                assert time.monotonic() < deadline
                time.sleep(.05)
        else:
            while len(list(Path('.').glob('*.sent'))) < 2:
                assert time.monotonic() < deadline
                rclpy.spin_once(node, timeout_sec=.02)
            end = time.monotonic() + .6
            while time.monotonic() < end:
                rclpy.spin_once(node, timeout_sec=.02)
            print(f'{version} received {received}')
            for key in ('short', 'long'):
                assert received[key] == [version + str(i) for i in range(4)]
            assert sorted(received['common']) == [v + str(i) for v in ('v2','v3') for i in range(4)]
            Path(version + '.checked').touch()
        node.destroy_node()


def run():
    processes = []
    try:
        for role in ('reader','writer'):
            for version in ('v2','v3'):
                env = dict(os.environ, RMW_IMPLEMENTATION='rmw_agnocast',
                           LD_PRELOAD=os.environ['AGNOCAST_HOOK'])
                if version == 'v2':
                    env['LD_LIBRARY_PATH'] = '/candidate:' + env['LD_LIBRARY_PATH']
                processes.append(subprocess.Popen([sys.executable,'-u',__file__,version,role],env=env))
        for process in processes:
            assert process.wait(22) == 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
                process.wait(5)


if len(sys.argv) == 1:
    run()
else:
    endpoint(*sys.argv[1:])
