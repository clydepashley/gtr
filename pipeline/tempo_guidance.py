"""Compile reviewed book-tempo references independently of practice playback."""
import json
from pathlib import Path

BEATS = {'whole': (4, '𝅝'), 'half': (2, '𝅗𝅥'), 'quarter': (1, '♩'), 'eighth': (.5, '♪')}
QUALIFIERS = {
    'exact': '', 'about': 'About ', 'target': 'Final target: ',
    'eventual': 'Eventual target: about ', 'maximum': 'No faster than ',
    'suggested': 'Suggested: ',
}


def compile_guidance(root, exercise_ids):
    """Sidecar survives re-publication of model checkpoints; reject stale IDs/sources."""
    root = Path(root)
    path = root / 'data/tempo-guidance.json'
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if data.get('schemaVersion') != 1 or data.get('status') != 'reviewed':
        raise ValueError('Tempo guidance must use schemaVersion 1 and be reviewed')
    scores = data['scores']
    unknown = set(scores) - set(exercise_ids)
    if unknown:
        raise ValueError('Tempo guidance references unknown scores: ' + ', '.join(sorted(unknown)))
    compiled = {}
    for ident, entries in scores.items():
        if not isinstance(entries, list) or not entries:
            raise ValueError(f'{ident}: tempo guidance needs at least one entry')
        compiled[ident] = []
        for entry in entries:
            text = entry.get('text', '')
            if not isinstance(text, str) or not text.strip() or not entry.get('sources'):
                raise ValueError(f'{ident}: tempo guidance needs text and source pages')
            item = {'text': text, 'sources': []}
            for source in entry['sources']:
                page = source.get('pdfPage')
                if type(page) is not int or page < 1 or source.get('kind') not in ('score', 'study-notes'):
                    raise ValueError(f'{ident}: invalid tempo source')
                image = f'assets/noad/page-{page:04}.png'
                if not (root / image).is_file():
                    raise ValueError(f'{ident}: missing tempo source image {image}')
                item['sources'].append({**source, 'image': image})
            if 'metronome' in entry:
                metro = entry['metronome']
                unit, dots, bpm = metro.get('beatUnit'), metro.get('dots', 0), metro.get('perMinute')
                qualifier = metro.get('qualifier')
                if (unit not in BEATS or type(dots) is not int or not 0 <= dots <= 2
                        or type(bpm) not in (int, float) or not 0 < bpm <= 400
                        or qualifier not in QUALIFIERS):
                    raise ValueError(f'{ident}: invalid metronome marking')
                quarters, symbol = BEATS[unit]
                factor = quarters * sum(.5 ** i for i in range(dots + 1))
                item['metronome'] = {
                    **metro, 'dots': dots,
                    'prefix': QUALIFIERS[qualifier],
                    'display': f'{QUALIFIERS[qualifier]}{symbol}{"·" * dots} = {bpm:g}',
                    'spoken': f'{QUALIFIERS[qualifier]}{bpm:g} {["", "dotted ", "double-dotted "][dots]}{unit} notes per minute',
                    'quarterBpm': bpm * factor,
                }
            compiled[ident].append(item)
    return compiled
