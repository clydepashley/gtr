# Local library format, version 1

Import accepts UTF-8 JSON files up to 32 MiB, containing at most 1,000 scores and 150,000 note events. PDF, JavaScript and standalone MusicXML imports are not supported. The private preparation script in the personal app exports the complete compiled library into this format.

```json
{
  "format": "learning-guitar-library",
  "version": 1,
  "id": "my-library",
  "title": "My practice library",
  "chapters": [{"id": "lesson-one", "title": "Lesson one", "number": 1}],
  "exercises": []
}
```

The example is a shape reference; a valid library needs at least one score. Each exercise contains an ID, title, subtitle, key, chapterId, arrangement (`solo` or `duet`), meter in quarter beats, timeSignature, measureCount, pickupBeats, tracks, and score-partwise MusicXML in `musicXml`. Each track has beat/duration/sounding MIDI pitch events. A null pitch is a rest. Guitar notation is written an octave above the sounding pitch. Structured scores also include contiguous measures and their expanded playOrder. See the included `repertoire/library.json` for full score records (wrap its chapters/exercises with the envelope above to make an import file).

Optional tempoGuidance and transcription quality issues survive import. MusicXML retains fingerings and technical markings; the app’s three fingering modes filter a display copy. Source images, script filenames, network links and unrecognized metadata are removed. Scanned pages are not needed to render notation.

An unmeasured opening can set `freeTime: true` on the exercise and its unmeasured entries in `measures`; each section still supplies its actual quarter-beat duration. The practice click is unaccented there. An event with a source-verified tie across a written repeat can set `tieToBeat` to the destination measure’s score beat. Playback sustains it only across that actual jump; starting a selected section attacks normally. `coalesceUnisons: true` combines simultaneous same-pitch attacks while preserving the longest held value. These fields do not change the engraved MusicXML.

IDs are namespaced per imported library so a private score cannot replace a built-in score. Imports are validated before an atomic IndexedDB replacement. Unsupported versions, external XML declarations, network-bearing markup, duplicate IDs and invalid playback bounds are rejected. This is a validated LearningGuitar interchange format, not a general notation-file converter or an independent musical-accuracy audit.
