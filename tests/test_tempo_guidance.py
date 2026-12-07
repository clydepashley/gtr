import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'pipeline'))
from tempo_guidance import compile_guidance


class TempoGuidanceTests(unittest.TestCase):
    def test_book_references_keep_units_limits_and_cross_references(self):
        ids = {json.loads(p.read_text())['id'] for p in (ROOT / 'data/exercises').glob('*.json')}
        result = compile_guidance(ROOT, ids)
        pavane = next(e['metronome'] for e in result['noad-piece-156'] if 'metronome' in e)
        self.assertEqual(pavane['beatUnit'], 'half')
        self.assertEqual(pavane['perMinute'], 80)
        self.assertEqual(pavane['quarterBpm'], 160)
        saraband = result['noad-piece-185'][0]['metronome']
        self.assertEqual(saraband['display'], 'No faster than ♩ = 52')
        self.assertEqual([s['pdfPage'] for s in result['noad-piece-135'][0]['sources']], [135, 133])
        self.assertNotIn('second-position-118', result)
        # A word-only marking must not acquire an estimated numerical tempo.
        self.assertNotIn('metronome', result['noad-piece-210'][0])

    def fixture(self, root, metro=None):
        (root / 'data').mkdir()
        (root / 'assets/noad').mkdir(parents=True)
        (root / 'assets/noad/page-0007.png').touch()
        entry = {'text': 'Flowing.', 'sources': [{'pdfPage': 7, 'kind': 'study-notes'}]}
        if metro is not None:
            entry['metronome'] = metro
        data = {'schemaVersion': 1, 'status': 'reviewed', 'scores': {'test': [entry]}}
        (root / 'data/tempo-guidance.json').write_text(json.dumps(data))

    def test_dotted_beat_conversion_does_not_replace_printed_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root, {'beatUnit': 'quarter', 'dots': 1, 'perMinute': 60, 'qualifier': 'about'})
            mark = compile_guidance(root, {'test'})['test'][0]['metronome']
            self.assertEqual(mark['quarterBpm'], 90)
            self.assertEqual(mark['display'], 'About ♩· = 60')
            self.assertIn('60 dotted quarter notes', mark['spoken'])

    def test_unknown_score_and_missing_source_fail_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            with self.assertRaisesRegex(ValueError, 'unknown scores'):
                compile_guidance(root, {'different'})
            (root / 'assets/noad/page-0007.png').unlink()
            with self.assertRaisesRegex(ValueError, 'missing tempo source'):
                compile_guidance(root, {'test'})

    def test_ambiguous_units_and_unreviewed_data_are_not_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root, {'beatUnit': 'unknown', 'perMinute': 80, 'qualifier': 'about'})
            with self.assertRaisesRegex(ValueError, 'invalid metronome'):
                compile_guidance(root, {'test'})
            path = root / 'data/tempo-guidance.json'
            data = json.loads(path.read_text())
            data['status'] = 'candidate'
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'reviewed'):
                compile_guidance(root, {'test'})


if __name__ == '__main__':
    unittest.main()
