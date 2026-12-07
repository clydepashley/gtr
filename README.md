# LearningGuitar

**Public release:** publish only the separate `public-site/` folder. Its README explains GitHub Pages setup. The personal book data in this workspace must remain private. `python3 scripts/prepare_public.py` prepares the isolated release from allowlisted files and `public-repertoire/`; `python3 scripts/export_private_library.py` creates the private 175-score import file in `private-libraries/`. The public app imports that file locally through **Your local libraries → Import library**, persists it in IndexedDB, and can remove it without deleting the backup on disk. Neither script uploads anything.

A local guitar practice room for Frederick M. Noad’s **Solo Guitar Playing, Book I**. The library contains **175 scores: 140 numbered entries and 35 solo pieces**, with the original checked exercises 115–119 retained. Every numbered exercise from 1–139 is included, with 49a/49b separate; the ensemble appendix is excluded.

## Open and practise

Open **index.html** in a browser. All scripts, the notation renderer and instrument sounds are included; the player makes no requests to external services. If your browser restricts local files, double-click **Start.command** on macOS, or run `python3 launch.py`. The optional launcher serves only your own computer and chooses a free port.

Choose an exercise, set the tempo and press Play. For duet exercises, bass and metronome are on by default; enable **Main melody** to hear a reference. Each track has its own mute and volume. **Exercise 118 is a solo piece:** its upper and lower voices share one **Guitar part** switch, alongside the metronome. There is no separate bass control or bass MIDI track for this exercise. Tempo changes affect timing, not pitch.

The library groups exercises and solo pieces by the book’s numbered lessons. Click a lesson heading to expand or collapse it, or use **Expand all / Collapse all**. Your choices are remembered. Search matches exercise details and lesson titles, opening matching groups temporarily; clearing search restores your chapter choices. Lessons without imported scores are omitted. Previous/next navigation opens the destination lesson automatically.

**Book tempo** above the score shows source markings and piece-specific recommendations found in the introductory study notes. There are references for 32 scores, including 19 numeric recommendations. Each links to its original PDF page scan. Approximate targets and maximum speeds retain their qualifiers; beat units are preserved (Milan’s Pavane specifies half note ≈ 80, equivalent to quarter note ≈ 160 on the player). Italian terms are not assigned invented BPM values. These references stay visible in every fingering mode and never change your saved practice tempo. Where no piece-specific guidance was found, the panel is omitted.

The score is engraved from MusicXML into **SVG by OpenSheetMusicDisplay 3.0.0**, using its bundled VexFlow renderer. It reflows to the available width. The original system breaks are respected when available; narrower screens can introduce more breaks. Fingering modes are **None**, **Shifts (−)** and **All**. The middle mode preserves minus-prefixed fingerings. The initial five scores contain 171 fingerings, including two shifts; imported scores retain their own additional fingerings. Right-hand p/i/m/a labels, circled string numbers, Roman positions and full/half barre spans are also supported. Barre and string indications remain visible when fingerings are hidden. Fingerings, their placement, slurs and beam groups are encoded as musical data. The score is not a scan with white masks.

The player supports count-ins, one/four/eight/infinite repetitions, and a selected bar range. Click a measure to start there. Exercise 117's melody pickup is on the last count-in click. Turning count-in off retains the pickup. Exercise 119 is in 3/4. Imported pieces follow written repeats and endings during whole-piece playback; a selected bar range plays once per practice pass. Meter changes and partial ending measures retain their durations. Tempo is quarter notes per minute. Space plays/pauses when you are not editing a control. MIDI export includes one pass of the chosen section, current tempo, count-in and enabled tracks.

Settings are saved locally by the browser. The print link retains the original scan-based PDF of 115–119 without fingerings. The Source and transcription notes panel links to the original page scans for imported scores. Generated `.musicxml` files are also included for opening the engraved scores in other notation software. Written guitar pitches sound one octave lower: canonical events store both sounding MIDI pitches and explicit written spellings, and validation checks they agree.

## Project structure

- `index.html`, `styles.css`, `app.js`: practice interface and track controls.
- `score.js`: OSMD SVG rendering, fingering filtering and clickable measure bounds.
- `playback-control.js`: play/pause intent, including cancellation during asynchronous audio startup. The button icon remains in the DOM throughout playback.
- `audio.js`: Web Audio sampler and beat-based look-ahead scheduler.
- `midi.js`: standard MIDI file export.
- `data/exercises/*.json`: canonical records. Version 2 holds the checked seeds; version 3 holds MusicXML plus deterministically derived playback data.
- `data/exercises/*.musicxml`: generated notation interchange files.
- `data/tempo-guidance.json`: reviewed tempo references from the score and study notes; merged into browser records by the compiler, independently of audio timing.
- `data/chapters.json`: lesson titles and source-page boundaries from the book’s contents, used to group the compiled library.
- `data/exercises/*.js`, `data/catalog.js`: generated browser data. Individual exercises and their MusicXML load on demand, including through `file://`.
- `vendor/`: pinned OSMD 3.0.0 bundle and license notices, included for offline use.
- `assets/`: original scans, printable PDF and embedded instrument audio. The note sounds were rendered locally from the installed macOS instrument bank; playback itself has no macOS dependency.
- `pipeline/`: book preparation, model adapters, validation, MusicXML generation, review and compilation.
- `tests/`: scheduling, MIDI, audio-start cancellation, score/audio consistency and ingestion checks.

No framework, package installation, API key or build step is needed to use the player. It can be served by any static web server. The initial five exercises were checked against the source. New Sol imports are machine-validated, with specific uncertainties visible in the app; they have not received a complete manual note-by-note audit. The reproducible discovery, cropping, transcription and review checkpoints are in `work/full-book`.

## Add or correct an exercise

Edit its JSON, validate and compile with:

```sh
python3 pipeline/compile.py
node --test tests/*.test.js
python3 -m unittest discover -s tests -p 'test_*.py'
```

The compiler publishes reviewed version-2 seeds and structurally validated version-3 imports, and generates both MusicXML and browser data. MusicXML imports are validated again and their playback is regenerated from the notation before publication. Do not edit the generated JS or MusicXML directly. Refer to `pipeline/README.md` for the whole-book workflow and how to select a less expensive model.

## Verification scope

The full import passed 75 automated tests and 525 whole-piece/section audio and MIDI checks across all 175 scores. All 175 also rendered in a browser with complete clickable bar coverage and no console errors. Full/half barre spans, guitar string numbers, harmonic span display, representative fingering modes, and mouse Play/Pause received targeted visual checks. These are structural and interaction checks, not a complete manual pitch audit.

For the initial five scores, all fifteen exercise/fingering combinations were checked in a local browser preview: 0 scanned images, the expected fingering counts and complete clickable measure coverage. Repeated short and long mouse clicks, measure seeking and a 390-pixel layout were tested. Automated checks compare exported pitches, rhythms and voices against playback events, preserve pickup and slur notation, and exercise canceled or failed audio starts. The original scans remain the reference for musical correctness.

Direct `file://` navigation was unavailable in the automated test browser; the project avoids fetch and JavaScript modules to support local-file use and includes the tested HTTP serving option. The tests do not establish subjective sound quality or automatic pitch recognition from unseen scans.

## Later notation and playback

The full-book importer is documented at the top of `pipeline/README.md`. It uses Sol by default, accepts another model with `--model`, caches immutable raw calls and keeps other models’ candidates separate for comparison. Discovery found 140 numbered entries (1–139, including separate 49a/49b) and 35 named pieces. The ensemble appendix is excluded by request.

MusicXML retains ornaments, articulations, dynamics, technical markings, repeats and navigation. The current audio plays principal notes for ornaments, with a note on affected scores; grace notes borrow a short duration from the following main note. Dynamics and articulations are displayed without an expressive performance simulation. Source-checked natural and octave harmonics in El Testamen use their sounding pitches in playback and MIDI, with the regular guitar sample. Any unresolved harmonic or transcription ambiguity remains visible with the score. Structural checks are not a guarantee of correct visual note reading.

## Third-party software

OpenSheetMusicDisplay 3.0.0: https://opensheetmusicdisplay.org/ — BSD-3-Clause, see `vendor/OSMD-LICENSE`. Bundled dependency notices, including VexFlow, are in `vendor/opensheetmusicdisplay.min.js.LICENSE.txt`. Only OSMD's open-source engraving is used; playback uses this app's own Web Audio engine.
