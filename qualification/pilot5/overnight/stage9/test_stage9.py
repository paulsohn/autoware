"""Exercise ordering and restart logic without a driver or timing measurements."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

# The assembled runner imports the laptop's monitor. Tests supply a fake.
with patch.dict(sys.modules, monitor=MagicMock()):
    import stage9


class CampaignTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / 'inputs.sha256').write_bytes(b'fixture')
        self.calls = []
        self.failure = ('p5', 'micro-scalar-10-8')

    def launch(self, args, **kwargs):
        arm, case = args[2:4]
        self.calls.append((arm, case))
        result = MagicMock()
        result.poll.return_value = result.returncode = int((arm, case) == self.failure)
        return result

    def campaign(self):
        record = dict(metrics={'sample': [1, 1, 1]}, cpu_s=1, peak_child_kib=1)
        with patch.object(stage9, 'verify'), patch.object(stage9, 'read', return_value='0'), \
                patch.object(Path, 'read_bytes', return_value=b'fixture'), \
                patch.object(stage9.subprocess, 'Popen', self.launch), \
                patch.object(stage9, 'metrics', return_value=record), patch('builtins.print'):
            stage9.run(self.root, True)

    def test_failed_block_is_excluded_and_replayed_in_full(self):
        with self.assertRaisesRegex(RuntimeError, 'Failed blocks'):
            self.campaign()
        self.assertEqual(len(list(self.root.glob('*/validated.json'))), 180)
        self.assertFalse((self.root/'0-micro-scalar-10-8/validated.json').exists())
        self.assertTrue((self.root/'0-micro-scalar-10-8/failure').exists())
        self.calls.clear()
        self.failure = None
        self.campaign()
        self.assertEqual(len(self.calls), 30)
        self.assertEqual(len(list(self.root.glob('partial-*/failure'))), 6)
        self.assertEqual(len(list(self.root.glob('*/validated.json'))), 186)

    def test_complete_matrix(self):
        self.failure = None
        self.campaign()
        self.assertEqual(len(self.calls), 792)
        for arm, expected in zip(stage9.ARMS, (186, 186, 132, 144, 144)):
            self.assertEqual(sum(a == arm for a, _ in self.calls), expected)
        report = stage9.rows(self.root/'summary.csv')
        self.assertTrue(report)
        for row in report:
            self.assertEqual(int(row['pairs']), 24 if row['case'] == 'cloud-cie-50-loan' else 6)
