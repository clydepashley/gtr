# Full-book MusicXML import (schema 3)

The Noad import covers all 140 numbered entries (49a/49b are separate) and 35 named pieces. The ensemble appendix is excluded by request. Discovery covers PDF pages 43–214; page 215 was visually checked and is blank. The original source is unchanged.

`data/chapters.json` records the book’s lesson names and PDF-page boundaries from its contents (PDF pages 6–13). The compiler assigns each score to the lesson containing its first source page, and rejects ambiguous or missing assignments for configured books. The five legacy seeds use explicit source-page mappings in that file. Only lessons with published scores enter the catalog. Chapter IDs are stable so collapsed/expanded preferences survive recompilation; no model call is needed for grouping.

The five checked seed exercises remain schema 2. New material uses schema 3: **MusicXML is the notation source**, with deterministic Python extraction of pitches, timing, chords, voices, pickup bars, changing meters, partial final bars, grace-note timing, ties and repeat/navigation order. The model does not generate MIDI numbers or Web Audio schedules. This preserves later guitar notation without repeatedly extending a narrow note-list schema. `musicxml_import.py` supplies the derived player records; `compile.py` supports both versions.

Left-hand fingerings, right-hand plucking, string numbers, Roman position labels, full/half barre words and span brackets, tuplets, ornaments, articulations and dynamics remain in MusicXML. OSMD renders it; its display adapter maps plucking letters to supported fingering text, string digits to circled Arabic numbers, and barre brackets to supported dashed spans. It swaps accompaniment voice IDs only in the display copy to match OSMD's upper-voice rest convention, and groups beginner count labels. Canonical notation and audio voice IDs are unchanged. All/None/Shifts filters fingering annotations; barre/position labels remain visible. Ornaments are displayed, but the current audio plays their principal notes and lists this limitation on the affected score. Grace notes borrow up to a quarter beat from their main note. Harmonic sounding-pitch ambiguities are flagged rather than silently resolved. Audio dynamics and articulation are not a performance interpretation of the notation.

Whole-piece playback follows written repeats and first/second endings. A selected bar range plays once per chosen practice pass. The transport tracks written measure numbers through jumps and uses the meter of each measure for clicks. Tempo is explicitly quarter notes per minute. Solo scores retain every voice on one Guitar part channel.

For source-verified harmonic base pitches, note-level `play/other-play` with `type="guitar-harmonic-semitones"` supplies an explicit interval (0, 12, 19, 24 or 28). This app-specific value uses MusicXML's standard [other-play extension point](https://www.w3.org/2021/06/musicxml40/musicxml-reference/elements/other-play/); other notation players may ignore it. The parser applies it after the guitar's normal octave transposition, preserving written pitch and technique. El Testamen's intervals were checked against this book's harmonic explanation and study notes. Audio uses the regular guitar sample rather than a separate harmonic timbre. Unspecified harmonic intervals still receive a warning.

The CLI uses the existing Codex sign-in, not browser credentials or an API key. Model workers have no shell, apps, browser or image-inspection tools; all images are explicitly supplied. Raw prompts, images, response JSON, structured schema, invocation, usage and diagnostics are retained under `work/full-book/calls/`. Each call's hash includes model, effort, prompt, schema and input image hashes. A failed immutable attempt is retained for diagnosis. Discovery results join continuations before rendering individual system crops at 360 dpi. Python validates timing and ties, then sends up to two source-grounded correction requests for invalid XML. It never changes pitches merely to make a duration check pass.

```sh
python3 pipeline/full_book.py prepare
python3 pipeline/full_book.py discover --model gpt-6.2-sol --workers 4
python3 pipeline/full_book.py make-jobs
python3 pipeline/full_book.py transcribe --model gpt-6.2-sol --workers 4
python3 pipeline/full_book.py status
python3 pipeline/full_book.py publish
```

Transcription accepts `--only 117,noad-piece-150` and `--exclude ...`. Completed result files are checkpoints. Raw call cache is content-addressed. A different transcription model writes candidates under `work/full-book/trials/MODEL/results`, preserving the Sol imports, so a cheaper model can be evaluated against the same crops. Publication reads only the main results directory. To deliberately reprocess a completed job after changing its prompt or input, move its result checkpoint to an audit/backup folder first; the raw cache then decides whether a model call is needed.

### Tempo from introductory text

Score-system crops intentionally exclude prose. Tempo references therefore have a separate reviewed input, `data/tempo-guidance.json`, keyed by stable exercise ID. `tempo_guidance.py` validates it and `compile.py` merges it into each lazy browser record as `tempoGuidance`. Re-publishing model checkpoints preserves these references. They do not alter canonical MusicXML, player events, MIDI tempo, or the user's saved practice speed. Printed tempo directions remain in MusicXML; prose recommendations are visibly attributed above the score instead of being presented as original engraved markings.

For future imports, review the named study-note section on the piece's starting page and preceding pages, as well as the score. OCR is a locator, not evidence for a musical beat symbol. Match the heading and composer to the piece: adjacent pages often discuss a different work. A separate inexpensive-model pass can propose the sidecar entries from this bounded context without retranscribing any notes. Keep proposals outside `data/` until source-checked. Preserve wording such as “about,” “eventual,” “no faster than,” and “probably”; distinguish performance tempo from local slow-practice advice. Do not assign numerical ranges to Italian words. Resolve explicit cross-references with both source pages, and inspect numeric beat units in the scan. Any uncertainty stays in review rather than becoming a published guess.

The sidecar has `schemaVersion: 1`, `status: "reviewed"`, and `scores: {ID: [entries]}`. Each entry has `text` and `sources: [{kind: "score" | "study-notes", pdfPage: N}]`. Optional `metronome` contains `beatUnit` (whole/half/quarter/eighth), `dots` (0–2), `perMinute`, and `qualifier` (exact/about/target/eventual/maximum/suggested). Sources must have matching `assets/noad/page-NNNN.png` scans. The compiler rejects unknown IDs, missing source images, invalid units and unreviewed sidecars; it computes a quarter-note equivalent only for displaying how a non-quarter marking relates to the player. It does not choose a practice speed. Source-checked examples include the half-note unit for Milan’s Pavane, Telemann’s reference to Purcell’s Minuet, and the Saraband’s upper limit of quarter note = 52.

A successful timing check does not establish that every pitch matches the scan. Published schema-3 records are labeled **validated**, not manually reviewed, with source-page links and the model's specific uncertainties available in the app. Results with structural errors are retained for repair and do not enter the playable catalog. The initial format test retranscribed 117 and matched all 69 note/rest events, including voice assignments, against the audited seed.

Run checks with `python3 -m unittest discover -s tests -p 'test_*.py'` and `node --test tests/*.test.js`. Browser checks are still needed for engraving quality. The older note-list pipeline below remains useful for controlled benchmarks and simple imports.

### Private Book Two import

`private_book.py` uses the approved Sol workflow with a separate source manifest, chapter plan, inventory, crop cache and result checkpoints under `work/noad-book-two/`. Its inventory covers 42 numbered exercises, the 120 Giuliani arpeggio studies and 31 named pieces. Four full-width system crops per transcription keep long pieces within the response budget; opening and neighboring systems supply context without becoming duplicate targets. Completed chunks are reused on retries. Repairs retain their original responses and validation history.

```sh
python3 pipeline/private_book.py status
python3 pipeline/private_book.py transcribe --workers 4 --only SCORE_ID --round 2
python3 pipeline/private_book.py repair --workers 4 --round 2
python3 work/noad-book-two/finalize.py
python3 pipeline/private_book.py export
node work/noad-book-two/verify_library.js
```

Export requires all 193 results to validate and writes only `private-libraries/Noad-Book-II.learningguitar.json`. It does not publish to the app catalog. Import that file through **Your local libraries → Import library**. The private finalizer records source-reviewed tempo guidance, harmonic intervals and Recuerdos navigation. Source PDF, crops, model outputs and the pack remain outside `public-site/` and are ignored by Git.

Unmeasured passages retain `senza-misura`; playback supplies an unaccented practice pulse. Ossia and cue notes stay in the engraving but are excluded from audio and MIDI. Ties resolve in musical time rather than XML voice-block order. A unique tied chord tone may continue in another voice; ambiguous matches still fail validation. A first-ending tie can return to an explicit stop at the repeat start, represented by the derived event's `tieToBeat`. The player sustains it only when that jump is taken. Triplet serialization is rounded to avoid negative near-zero onsets, and validation tolerates only sub-nanobeat float noise in older exports. These generic parser features do not add private repertoire to the public edition.

---

# Legacy schema-2 ingestion and benchmarks

The commands and review rules below apply to `book.py` and its simpler note-list format. Use the schema-3 workflow above for this full-book import, including later notation and changing meters.

The model is a replaceable transcription worker. Python handles extraction, crops, job assembly, caching, validation and publication. The browser only consumes the resulting exercise records. This separates initial development from the cost of processing a 200-page book.

## A repeatable, cheaper-model workflow

1. Render the PDF once, at 160 dpi by default.
2. Discover exercise regions one page at a time. Cache every result. Join continuations by exercise number.
3. Send only an exercise's relevant crops to a vision model. Return the strict `schema.py` contract, not HTML or app code.
4. Check durations, rests, voices, pickup bounds, written/sounding pitch agreement, fingering labels, slur/beam endpoints and arrangement in code. Pixel masks are not needed for new engraved-score imports.
5. Benchmark a candidate model against the checked exercises 115–119 before processing the entire book. Use the same discovery/transcription tasks with a different `--model`; no application code changes.
6. Review uncertain passages and samples of apparently confident results. A model's confidence is not a guarantee of correct pitch. Mathematical validation cannot prove that a note was read correctly.
7. Mark checked exercises reviewed and compile them into the catalog. Only reviewed exercises reach the player.

Every page and exercise result records its model, token usage, input signature, confidence, validation errors and review flags. Re-running an unchanged job skips the API call. Changing the model, images, prompt or schema creates a different signature. Run larger batches only after the benchmark is satisfactory. Start with one worker; at most four are supported. Each command defaults to at most ten new calls.

## Commands

Run from the project folder. Install the optional ingestion dependencies once:

```sh
python3 -m pip install -r pipeline/requirements.txt
python3 pipeline/book.py prepare /path/to/book.pdf --book pipeline/work/book --book-id my-book
```

Set `OPENAI_API_KEY` in your environment to use the OpenAI Responses adapter. Never put it in browser files. The model name is required and has no hardcoded default. Substitute a vision-capable model available to your API account:

```sh
python3 pipeline/book.py discover --book pipeline/work/book --model YOUR_MODEL --pages 1,2 --dry-run
python3 pipeline/book.py discover --book pipeline/work/book --model YOUR_MODEL --pages 1,2
python3 pipeline/book.py make-jobs --book pipeline/work/book
python3 pipeline/book.py transcribe --book pipeline/work/book --model YOUR_MODEL --limit 3 --dry-run
python3 pipeline/book.py transcribe --book pipeline/work/book --model YOUR_MODEL --limit 3
python3 pipeline/book.py report --book pipeline/work/book
```

A dry run makes no model calls. Discovery and transcription can use different models. To send a difficult exercise to a stronger model, rerun only that exercise:

```sh
python3 pipeline/book.py transcribe --book pipeline/work/book --model YOUR_REVIEW_MODEL --exercise 117
```

The model flags stay visible in the result. Inspect the score and correct `results/117.json` if needed. Resolve its `quality.issues`, then:

```sh
python3 pipeline/book.py revalidate --book pipeline/work/book --exercise 117
python3 pipeline/book.py approve --book pipeline/work/book --exercise 117 --note 'Checked pitches, rhythm, fingerings, slurs and solo/duet arrangement against the scan'
python3 pipeline/book.py publish --book pipeline/work/book
```

For a large book, repeat discovery/transcription runs until no pending calls remain. `--workers 2` permits two independent jobs concurrently. Completed results survive an interrupted later job. No whole-book request is sent. The source PDF remains unmodified.

## Compare models before choosing one

Keep candidates in separate working book folders so the benchmark results are retained. The shipped JSON files are the initial reference set:

```sh
python3 pipeline/book.py evaluate --candidate pipeline/work/cheap-model/results
```

This reports exact note recall, missing/extra notes and structural errors per track. It also compares written spellings, semantic fingerings, slurs, beams and solo/duet arrangement. Span comparisons use musical positions rather than array indices, so equivalent event ordering does not cause a mismatch. Review the rendered score against its scan too. If the cheaper model struggles with slurs, accidentals, multi-voice accompaniment or page continuations, route those examples to a stronger model and keep the failures as regression fixtures. The existing five exercises are a useful pilot, not proof of performance over every engraving style in the full book.

## Other providers or local models

Pass `--adapter /absolute/path/to/executable` to `discover` or `transcribe`. The executable reads one JSON request from stdin with `model`, `prompt`, local `images` paths and `schema`. It returns one schema-conforming JSON object on stdout. Logs belong on stderr. No OpenAI key is used in this mode. `tests/test_pipeline.py` provides a complete mock adapter example.

The OpenAI adapter uses image inputs and strict structured output; references:
- https://developers.openai.com/api/docs/guides/images-vision
- https://developers.openai.com/api/docs/guides/structured-outputs

## Data conventions

`beat` and `duration` are quarter-note units. `timeSignature` preserves the printed meter; `meter` is its duration in quarter-note units. Pickup notes start at negative beats. A null pitch is a rest. MIDI 60 is sounding middle C. Ties are merged; slurs do not merge notes. Each polyphonic voice has its own integer `voice`. Melody voice zero must be rhythmically complete, including rests.

Systems refer to unchanged page image assets. Crop, fingering and bar rectangles are `[x,y,width,height]` in original page pixels. `shift` masks include both the preceding minus and the numeral. These legacy rectangles remain as optional source references for the seed exercises and their scan-based PDF. New imports leave `fingerings` and `bars` arrays empty; no pixel-precise masking task is needed. OSMD derives its measure hit regions from the engraving. The schema covers ordinary fixed-meter exercises; repeats, multiple endings and meter changes within an exercise should be explicitly flagged for review and schema extension rather than guessed.

The current app loads one exercise and its generated MusicXML on demand; scans are not loaded for normal score display. A 200-page book therefore does not require loading all scans at startup. The generated index contains only exercise metadata; source images remain shared reference assets for exercises on a page. Playback uses the same small instrument bank regardless of book size.


## Version 2 engraving contract

Each event has `writtenPitch: {step, alter, octave}` (null for rests) and `fingering: {text, placement, kind}` (null when absent). These are separate from sounding `pitch`. Preserve spelling: G-sharp and A-flat sound alike but are different notation. The compiler checks the guitar's one-octave transposition rather than guessing it.

`arrangement: "duet"` keeps the melody and accompaniment tracks separate. `arrangement: "solo"` puts all student voices in `tracks.melody`, uses voice 0 for the upper line and higher voice IDs for other lines, and leaves `tracks.bass` empty. Exercise 118 is the initial solo reference. Staff count and arrangement are separate fields, allowing later reviewed arrangements without changing the player.

`notation` stores the printed staff count, sounding octave shift (-1), slurs and beams. Span endpoints are zero-based event indices within their named track. Include printed rests in each voice. The exporter inserts timing gaps where necessary, splits held events at barlines with ties, and preserves slurs separately. `pipeline/musicxml.py` generates the MusicXML; the model never writes VexFlow objects, XML layout code or HTML.

The renderer filters MusicXML fingering annotations for the three display modes. It uses the same canonical events as audio and MIDI. Existing version 1 records need written spellings, semantic fingerings, spans and arrangement supplied and reviewed before compilation; the compiler deliberately rejects incomplete old records. Cache signatures include the schema and prompt, so the new contract invalidates old transcription caches.

The original system layout is a useful reference, not a requirement to squeeze every exercise onto its scanned number of lines. Complex tuplets, ornaments, alternate endings or changing meters still need visual review and may require extending this contract. Do not treat successful rendering as proof of a correct transcription.

## Deterministic playback encoding and voice conventions

Model requests use `schema.TRANSCRIPTION`, a strict version of the notation contract without `pitch` or `velocity`. `encoding.derive_playback` creates those fields from written spelling, the guitar's octave shift, track and voice. The browser continues to consume canonical schema version 2; no migration is needed for reviewed data. A written C-sharp cannot be encoded as C-natural MIDI by the model. Incorrectly read written notes still require source review.

Voice 0 is the student's upper/main line in `melody`. In `bass`, voice 0 is the principal lower accompaniment and voice 1 is its simultaneous upper line. Keep each contrapuntal line's ID through its whole measure, even after another voice stops. A single accompaniment line uses voice 0. Higher IDs remain available for additional chord tones. Do not reorder or swap voices note by note when they cross. The exporter uses this contract for stems and rest positions; playback levels are .82 for melody voice 0, .80 for bass voice 0 and .60 for secondary voices.

`check_voice_conventions` adds review flags for consistently inverted passages and isolated nonzero single-line IDs. These are review signals because genuine crossings can occur. It never silently swaps pitches or IDs. Beam validation rejects quarter-note or longer beam members, measure crossings, timing gaps and event indices inconsistent with musical order. Dotted eighths and eligible tuplets remain supported.

Each import preserves its raw response under `raw/` before deriving playback data. Cache signatures include the transcription schema, prompt and encoding version. `revalidate` regenerates playback fields after a reviewer edits written notation. Neither derivation nor successful MusicXML export marks an exercise reviewed. Publication still requires reviewed canonical data and successful validation.

The 360 dpi system-crop comparison is preserved in `work/benchmark-terra-sol-117-119`: GPT-6.1 Terra and GPT-6.2 Sol receive identical revised prompts, schemas and ordered crops for 117 and 119. The reference copies include the source-checked C-sharp in 117 and the three explicit rests found in the prior trial; current app records are separate. Larger images and the revised contract were tested together, so gains over the 180 dpi trial cannot be attributed to resolution alone. Manual system selection is not an automatic discovery benchmark.
