# Public repertoire and rights evidence

The public release includes only these independently sourced editions. No modern method-book scores, PDF pages, scans, text or fingering transcriptions are bundled.

| Piece | Edition | Rights evidence |
| --- | --- | --- |
| Adelita — Francisco Tárrega (1852–1909) | Guitar duo, arranged and typeset by J. J. Olson; Mutopia 2016/01/24-2102. Historical source: Valencia, Antich y Tena, plate A.y.T. 361. | [Mutopia edition record: Public Domain](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=2102) |
| Lágrima — Francisco Tárrega (1852–1909) | Guitar duo, arranged and typeset by J. J. Olson; Mutopia 2016/01/24-2103. Historical source: Madrid, Ildefonso Alier, plate 5230 A. | [Mutopia edition record: Public Domain](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=2103) |

Evidence checked on 6 December 2026. Both original LilyPond files explicitly declare `license = "Public Domain"`. The [Mutopia licensing explanation](https://www.mutopiaproject.org/legal.html) states that its Public Domain label means the contributor dedicated their contribution to the public domain and permits copying, modification, distribution, recording and performance. This covers the modern arrangement/engraving contribution as well as identifying historical compositions. It is a source-based rights assessment, not a claim that every jurisdiction has identical public-domain rules.

`repertoire/manifest.json` records exact source URLs, dates, credits, modifications and SHA-256 hashes. The original LilyPond and reference MIDI files are included so the provenance can be checked independently of any method book.

## Practice-edition conversion

The score data were derived from the LilyPond music tree, then checked by the app’s MusicXML timing/voice parser. Regular note-on pitches and positions match the source MIDI after merging simultaneous unisons; Adelita’s grace notes use the app’s existing on-beat timing approximation, so those note starts differ from LilyPond’s performance. The source MIDI contains one unexpanded traversal; the app plays both eight-bar written repeats, then returns to the first eight bars and stops at Fine.

The source’s final instruction is D.S. al Fine, with no segno glyph. This practice edition spells out D.C. al Fine and implements the intended return to the beginning. Position/barre directions, expressive dynamics and slides are omitted from this practice engraving. Ordinary left-hand fingerings, note spellings, voices, slurs and ties are retained. The linked original edition remains the reference for complete performance markings.

## Software and sound

Original application code: MIT (`LICENSE`). Notation: OpenSheetMusicDisplay 3.0.0, BSD-3-Clause; see `site/vendor/OSMD-LICENSE` and `site/vendor/opensheetmusicdisplay.min.js.LICENSE.txt` for bundled notices. The build preserves those notices. The public player generates its string tones mathematically and distributes no recorded instrument bank.
