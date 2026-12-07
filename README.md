# LearningGuitar

A practice partner for classical guitar. Slow things down, loop the tricky bars, and play along with the other guitar part.

- Read clean notation with optional fingerings.
- Control each guitar part and the metronome.
- Practise a few bars or repeat the whole piece.
- Export MIDI and keep your settings in your browser.

No account or backend needed. The public edition starts with Tárrega’s **Adelita** and **Lágrima**, in public-domain duet arrangements.

## Try it locally

With Python 3 installed, run these from the repository folder:

```sh
python3 public-site/scripts/build.py
python3 -m http.server 8080 --bind 127.0.0.1 --directory public-site/_site
```

Open [localhost:8080](http://localhost:8080), choose a piece, and press Play. **Space** plays or pauses.

## From printed page to playable music

The book-conversion pipeline turns scanned scores into notation and playback data:

```mermaid
flowchart TD
    PDF["Source PDF"] --> Pages["Render pages as images"]
    Pages --> Crops["Find each piece and crop its music"]
    Crops --> XML["AI transcribes the score into MusicXML"]
    XML --> Checks["Python checks structure and derives notes and timing"]
    Checks -->|Valid| Library["Compile the practice library"]
    Checks -->|Errors: up to two correction attempts| XML
    Library --> Score["Engraved notation in the browser"]
    Library --> Audio["Audio playback and MIDI export"]
```

Automatic checks catch timing and structure problems; they cannot guarantee every note was read correctly. Uncertain passages stay flagged for review. See the [conversion guide](pipeline/README.md) for commands, model options, and tests.

## Bring your own library

The original personal workspace contains 175 scores from Noad’s *Solo Guitar Playing, Book I*. Those scores and source scans are excluded from this repository’s public content.

Export an existing personal library with `python3 scripts/export_private_library.py`, then use **Your local libraries → Import library** in the app. Imported scores stay in that browser. Keep the export file private and backed up.

## Put it on GitHub Pages

In **Settings → Pages**, choose **GitHub Actions** as the source. Push to `main` and the [workflow](.github/workflows/pages.yml) tests, builds, and publishes only the public edition.

[Public score sources](public-site/REPERTOIRE.md) · [Privacy](public-site/PRIVACY.md) · [Notation renderer licence](vendor/OSMD-LICENSE)
