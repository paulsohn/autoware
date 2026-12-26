"""Produce identical CDR inputs for each build. No CDR crosses the measured topic."""
from pathlib import Path
from contextlib import ExitStack
import csv
import json
import struct
import copy
from autoware_perception_msgs.msg import (
    DetectedObject, DetectedObjects, TrackedObject, TrackedObjects, PredictedObject,
    PredictedObjects, ObjectClassification, PredictedPath, Shape)
from autoware_planning_msgs.msg import Trajectory, TrajectoryPoint
from geometry_msgs.msg import Point32, Pose, PoseStamped
from nav_msgs.msg import Path as RosPath
from rclpy.serialization import serialize_message, deserialize_message
from rosidl_runtime_py.set_message import set_message_fields

root = Path('/out/data')
types = dict(detected=DetectedObjects, tracked=TrackedObjects, predicted=PredictedObjects,
             trajectory=Trajectory, path=RosPath)


def load(path, name, count):
    with path.open('rb') as stream:
        for _ in range(count):
            length, = struct.unpack('<I', stream.read(4))
            buf = stream.read(length)
            assert len(buf) == length
            yield deserialize_message(buf, types[name])
        assert not stream.read(1)


def sample(name, source, msg):
    assert isinstance(msg, types[name])
    row = dict(name=name, source=source)
    if name in ('trajectory', 'path'):
        values = msg.points if name == 'trajectory' else msg.poses
    else:
        values = msg.objects
    row['size'] = len(values)
    row['no_class'] = row['no_footprint'] = row['no_paths'] = row['no_poses'] = 0
    row['boxes'] = row['cylinders'] = row['polygons'] = 0
    for obj in getattr(msg, 'objects', []):
        row['no_class'] += int(not obj.classification)
        row['no_footprint'] += int(not obj.shape.footprint.points)
        row['boxes'] += int(obj.shape.type == Shape.BOUNDING_BOX)
        row['cylinders'] += int(obj.shape.type == Shape.CYLINDER)
        row['polygons'] += int(obj.shape.type == Shape.POLYGON)
        if name == 'predicted':
            paths = obj.kinematics.predicted_paths
            row['no_paths'] += int(not paths)
            row['no_poses'] += sum(not p.path for p in paths)
    data = serialize_message(msg)
    row['cdr_bytes'] = len(data)
    streams[name].write(struct.pack('<I', len(data)))
    streams[name].write(data)
    rows.append(row)


def pair(name, source, msg):
    sample(name, source, msg)
    # Diagnostic only. Do not change the recorded data or feed artificial
    # geometry to the tracker. Only add points to otherwise empty footprints.
    probe = copy.deepcopy(msg)
    for obj in probe.objects:
        if not obj.shape.footprint.points:
            obj.shape.footprint.points.append(Point32())
    sample(name, source + '_filled', probe)


def controls():
    for name, elem in [('detected', DetectedObject), ('tracked', TrackedObject),
                       ('predicted', PredictedObject)]:
        obj = elem()
        obj.classification = [ObjectClassification(probability=1.)]
        obj.shape.type = Shape.POLYGON
        obj.shape.footprint.points = [Point32(x=x, y=y) for x, y in
                                      ((-.3, -.3), (.3, -.3), (.3, .3), (-.3, .3))]
        if name == 'predicted':
            obj.kinematics.predicted_paths = [PredictedPath(path=[Pose() for _ in range(10)])]
        group = types[name](objects=[copy.deepcopy(obj) for _ in range(100)])
        group.header.frame_id = 'map'
        sample(name, 'full100', group)
        last = group.objects[-1]
        for key, seq in [('one_class_empty', last.classification),
                         ('one_footprint_empty', last.shape.footprint.points)]:
            saved = seq[:]
            seq.clear()
            sample(name, key, group)
            seq.extend(saved)
        if name == 'predicted':
            last.kinematics.predicted_paths[0].path.clear()
            sample(name, 'one_pose_list_empty', group)
            last.kinematics.predicted_paths.clear()
            sample(name, 'one_path_list_empty', group)
    for name, cls in types.items():
        sample(name, 'outer_empty', cls())
    path = RosPath(poses=[PoseStamped() for _ in range(512)])
    sample('path', 'empty_strings', path)
    for p in path.poses:
        p.header.frame_id = 'long_frame_' * 6
    sample('path', 'long_strings', path)
    sample('trajectory', 'full100', Trajectory(points=[TrajectoryPoint() for _ in range(100)]))


rows = []
with ExitStack() as stack:
    streams = {name: stack.enter_context((root / (name + '.bin')).open('wb')) for name in types}
    for msg in load(root / 'bag-detected.cdr', 'detected', 36):
        pair('detected', 'tracker_bag', msg)
    for msg in load(root / 'bag-tracked.cdr', 'tracked', 32):
        pair('tracked', 'bag_tracker_output', msg)
    for record in json.loads((root / 'predicted.json').read_text()):
        msg = PredictedObjects()
        set_message_fields(msg, record)
        pair('predicted', 'planning_yaml', msg)
    for grid in ('fine', 'coarse'):
        road = Path('/out/capture') / grid / 'road'
        for name in ('detected', 'tracked', 'trajectory'):
            for msg in load(road / (name + '.cdr'), name, 346 if name == 'trajectory' else 120):
                sample(name, grid, msg)
                if name == 'trajectory':
                    path = RosPath(header=msg.header)
                    path.poses = [PoseStamped(header=msg.header, pose=p.pose) for p in msg.points]
                    sample('path', 'derived_' + grid, path)
    controls()
with (root / 'metadata.csv').open('w') as stream:
    writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
print(len(rows), 'samples per stack')
