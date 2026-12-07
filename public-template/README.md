# LearningGuitar

A small browser practice room with engraved scores, adjustable tempo, separate guitar and metronome tracks, fingering choices, section loops and MIDI export. No account, backend or external audio service is needed.

This public edition starts with **Adelita** and **Lágrima** by Francisco Tárrega, in **J. J. Olson’s public-domain arrangements for two guitars**. They are independently sourced from Mutopia. They are not transcriptions of a modern method book. See [the source and rights record](REPERTOIRE.md).

## Publish on GitHub Pages

1. Create a new public repository. Upload the contents of **this public-site folder only**, including the `.github` folder, to its `main` branch. Do not upload your personal LearningGuitar workspace or library import file.
2. In **Settings → Pages → Build and deployment**, choose **GitHub Actions**.
3. Run **Actions → Publish public practice room → Run workflow**, or push a change to `main`.
4. Open the URL reported by the deployment. All asset paths work under a project URL such as `https://USERNAME.github.io/LearningGuitar/`.

The workflow tests the app, audits the public file list, and uploads only the `_site` output. Pull requests run tests and the audit but do not deploy. The audit is a guard against accidental files; it is not legal clearance for new repertoire. Verify rights before adding any new scores. A build check cannot undo content already committed to a public repository.

GitHub’s [Pages workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) describes the deployment setup.

## Preview locally

With Python 3 and Node.js installed:

```sh
node --test tests/*.test.js
python3 scripts/build.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory _site
```

Open `http://127.0.0.1:8080`. Use an HTTP server rather than opening the HTML directly for reliable local-library storage. There is no package installation step.

## Add your own private library

Open **Your local libraries → Import library** and select a `.learningguitar.json` file exported from your personal LearningGuitar app. The imported scores join the chapter list and retain melody/bass grouping, fingerings, tempo references, repeats and playback.

The file is parsed in your browser and saved in IndexedDB. It is not uploaded or added to this repository. Re-importing the same library replaces that library without adding duplicates; invalid files leave the existing library intact. **Remove** deletes that library from this browser only.

Keep your import file as a backup. Browser storage can be cleared or evicted, and private browsing may erase it when the session ends. Each browser, device and website origin needs its own import. Original PDFs and page scans are not embedded in library files; page references let you consult your own book separately. See [privacy](PRIVACY.md) and [the library format](LIBRARY_FORMAT.md).

## Practice

Both guitar parts and the metronome are enabled on a fresh public installation. Turn off Guitar I/Main melody to practise with Guitar II. Solo imports keep all voices under one Guitar part switch. Set quarter-note BPM, click Play, and change tempo without changing pitch. Click a measure to start there, or loop a bar range.

The three fingering modes are None, Shifts (minus-prefixed fingerings), and All. The Mutopia starter editions have ordinary fingerings and no minus-prefixed shifts, so their Shifts view hides those ordinary fingerings. Private scores keep their own shift indications.

Playback is a practice reference: dynamics and slides are not expressive simulations, and grace notes borrow a short amount of the following note’s duration. See each score’s source notes for edition-specific changes.

## Project layout and maintenance

- `site/`: plain HTML, CSS and JavaScript; editable app source and two compiled public scores.
- `repertoire/manifest.json`: reviewed rights evidence, source URLs and SHA-256 checksums.
- `repertoire/library.json`, `scores/`: the public score data and MusicXML.
- `repertoire/sources/`: the original public-domain LilyPond and reference MIDI files.
- `scripts/build.py`: strict public file audit and allowlisted Pages staging.
- `tests/`: local-library validation, note scheduling and synthesized audio checks.

The notation renderer is bundled OpenSheetMusicDisplay 3.0.0 (BSD-3-Clause). Its licence and bundled dependency notices, including VexFlow, are retained in `site/vendor/`. Audio uses this app’s original procedural string synthesis; no operating-system instrument samples are distributed. App code uses the MIT licence. Repertoire and third-party code retain their own rights notices.

When updating the app, edit `site/` and run the checks above. When adding a score, verify both the composition and the particular arrangement/edition, record the evidence in the manifest, and keep the catalog, MusicXML and playback data synchronized. Local imports have no effect on the public catalog.
