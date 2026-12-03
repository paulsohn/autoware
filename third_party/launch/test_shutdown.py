# Copyright 2026 Taeseung Sohn
# SPDX-License-Identifier: Apache-2.0
"""Shutdown grace starts when the queued interrupt reaches the child."""
import signal
import sys
import time
import unittest

from launch import Event, LaunchDescription, LaunchService
from launch.actions import EmitEvent, ExecuteProcess, OpaqueFunction, RegisterEventHandler, TimerAction
from launch.event_handler import EventHandler
from launch.event_handlers import OnProcessExit, OnProcessIO
from launch.events import Shutdown
from launch.events.process import SignalProcess

CHILD = '''
import signal, sys, time
def interrupt(signum, frame):
    print('INT', time.monotonic(), flush=True)
    if sys.argv[1] != 'ignore':
        time.sleep(float(sys.argv[2]))
        sys.exit(0)
signal.signal(signal.SIGINT, interrupt)
print('READY', flush=True)
while True:
    signal.pause()
'''


class DelayedWork(Event):
    pass


class ShutdownTest(unittest.TestCase):
    def child(self, *, ignore=False, shutdown=True, cleanup=0.2):
        output, exits = bytearray(), []
        process = ExecuteProcess(
            cmd=[sys.executable, '-c', CHILD, 'ignore' if ignore else 'graceful', str(cleanup)],
            sigterm_timeout='0.4', sigkill_timeout='0.4', output='log')
        ready = False
        busy_queued = False

        def stdout(event):
            nonlocal ready
            output.extend(event.text)
            if not ready and b'READY' in output:
                ready = True
                return [EmitEvent(event=Shutdown(reason='test') if shutdown else
                                  SignalProcess(signal_number=signal.SIGINT,
                                                process_matcher=lambda action: action is process))]

        def exited(event, context):
            exits.append((event.returncode, time.monotonic()))
            return [EmitEvent(event=Shutdown(reason='child exited'))]

        # Model a busy launch event loop before it dispatches the queued interrupt.
        def delay(context):
            time.sleep(0.8)

        def queue_delay(context):
            nonlocal busy_queued
            if not busy_queued:
                busy_queued = True
                return [EmitEvent(event=DelayedWork())]

        service = LaunchService(noninteractive=True)
        service.include_launch_description(LaunchDescription([
            RegisterEventHandler(EventHandler(
                matcher=lambda event: isinstance(event, DelayedWork),
                entities=[OpaqueFunction(function=delay)])),
            RegisterEventHandler(OnProcessIO(target_action=process, on_stdout=stdout)),
            RegisterEventHandler(OnProcessExit(target_action=process, on_exit=exited)),
            process,
            RegisterEventHandler(EventHandler(
                matcher=lambda event: isinstance(event, Shutdown),
                entities=[OpaqueFunction(function=queue_delay)])),
            TimerAction(period=5.0, actions=[EmitEvent(event=Shutdown(reason='watchdog'))]),
        ]))
        self.assertEqual(service.run(), 0, output.decode())
        self.assertTrue(ready, output.decode())
        self.assertEqual(len(exits), 1, output.decode())
        interrupt_at = float(next(line.split()[1] for line in output.decode().splitlines()
                                  if line.startswith('INT ')))
        return exits[0][0], exits[0][1] - interrupt_at

    def test_delayed_interrupt_retains_grace(self):
        status, elapsed = self.child()
        self.assertEqual(status, 0)
        self.assertGreaterEqual(elapsed, 0.2)

    def test_ignored_interrupt_escalates_after_delivery(self):
        status, elapsed = self.child(ignore=True)
        self.assertEqual(status, -signal.SIGTERM)
        self.assertGreaterEqual(elapsed, 0.35)

    def test_direct_signal_does_not_start_shutdown_timers(self):
        status, elapsed = self.child(shutdown=False, cleanup=0.7)
        self.assertEqual(status, 0)
        self.assertGreaterEqual(elapsed, 0.7)


if __name__ == '__main__':
    unittest.main()
