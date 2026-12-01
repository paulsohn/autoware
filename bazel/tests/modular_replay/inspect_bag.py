# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Inspect the original SQLite recording without rewriting it or publishing DDS."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from rclpy.serialization import deserialize_message
from rosidl_runtime_py.utilities import get_message, get_message_namespaced_type
import yaml

def stamp_ns(stamp):
    return stamp.sec * 1_000_000_000 + stamp.nanosec


def inspect(metadata_path):
    metadata_path = Path(metadata_path).resolve()
    metadata = yaml.safe_load(metadata_path.read_text())['rosbag2_bagfile_information']
    database, = metadata['relative_file_paths']
    result = {'storage': metadata['storage_identifier'], 'topics': {}}
    with closing(sqlite3.connect((metadata_path.parent / database).as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError('Recording failed SQLite integrity check')
        result['start_ns'], result['end_ns'], result['message_count'] = db.execute(
            'SELECT min(timestamp),max(timestamp),count(*) FROM messages').fetchone()
        for identifier, name, recorded_type, serialization, qos in db.execute(
                'SELECT id,name,type,serialization_format,offered_qos_profiles FROM topics ORDER BY name'):
            interface = get_message_namespaced_type(recorded_type)
            message_type = '/'.join([*interface.namespaces, interface.name])
            first_time, first = db.execute(
                'SELECT timestamp,data FROM messages WHERE topic_id=? ORDER BY timestamp,id LIMIT 1',
                (identifier,)).fetchone()
            last_time, last = db.execute(
                'SELECT timestamp,data FROM messages WHERE topic_id=? ORDER BY timestamp DESC,id DESC LIMIT 1',
                (identifier,)).fetchone()
            message = deserialize_message(first, get_message(message_type))
            end = deserialize_message(last, get_message(message_type))
            entry = {
                'recorded_type': recorded_type, 'message_type': message_type,
                'serialization': serialization, 'offered_qos_profiles': qos,
                'count': db.execute('SELECT count(*) FROM messages WHERE topic_id=?', (identifier,)).fetchone()[0],
                'start_ns': first_time, 'end_ns': last_time,
            }
            if hasattr(message, 'header'):
                entry.update(frame=message.header.frame_id, first_stamp_ns=stamp_ns(message.header.stamp),
                             last_stamp_ns=stamp_ns(end.header.stamp))
            elif hasattr(message, 'stamp'):
                entry.update(first_stamp_ns=stamp_ns(message.stamp), last_stamp_ns=stamp_ns(end.stamp))
            if name == '/clock':
                entry.update(first_clock_ns=stamp_ns(message.clock), last_clock_ns=stamp_ns(end.clock))
            if hasattr(message, 'packets'):
                entry.update(first_packet_count=len(message.packets), packet_bytes=len(message.packets[0].data))
                entry['model_id'] = int(message.packets[0].data[-1])
            result['topics'][name] = entry
        expected = {item['topic_metadata']['name']: item for item in metadata['topics_with_message_count']}
        if set(expected) != set(result['topics']):
            raise ValueError('Metadata and database topic sets differ')
        for name, item in result['topics'].items():
            declared = expected[name]
            if declared['message_count'] != item['count'] or declared['topic_metadata']['type'] != item['recorded_type']:
                raise ValueError('Metadata and database topic declaration differ: ' + name)
        if metadata['message_count'] != result['message_count']:
            raise ValueError('Metadata and database message totals differ')
    result['duration_ns'] = result['end_ns'] - result['start_ns']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('metadata', type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.metadata), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
