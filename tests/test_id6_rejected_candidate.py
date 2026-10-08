"""A rejected community-art candidate must not emit another UI tree."""
import tempfile
import unittest
from pathlib import Path
from tools.prepare_id6_r16_candidate import prepare


class RejectedCandidateTests(unittest.TestCase):
    def test_stops_before_copy_or_helper_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(RuntimeError, 'fallback forbidden'):
                prepare(root / 'missing-source', root / 'tree', root / 'preview',
                        root / 'missing.so', root / 'originals')
            self.assertFalse((root / 'tree').exists())
            self.assertFalse((root / 'preview').exists())
