# Old films, tapes and letters

First look at `mementa.py status`: what may you look at, and what may you read? Everything below that runs on this computer sends nothing away. Install nothing without a yes.

**Sizes of pictures.** The pages are faster with small pictures. Mementa uses `sips` (is on every Mac) or ImageMagick (`magick`) when it is there. HEIC, TIFF and RAW pictures need one of them to be seen in every browser. A still of a film, and a public copy of a film, need `ffmpeg`.

**Films that no browser plays** (AVI, MPEG, some MOV): `mementa.py film all` makes a copy for the pages. Keep the old file: it is the original.

**The words of a recording.** `python3 mementa.py tools get speech --by "Rosa"`, then `python3 mementa.py words all`. It uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with the small Whisper model (both MIT) on this computer. On a Mac with an M chip, a recording of just under four minutes took about half a minute. The lines get their seconds: press one, and the sound begins there. You have a `.vtt` or `.srt` from another program? Put it beside the sound under the same name before `mementa.py add`.

[Its makers say](https://github.com/openai/whisper/blob/main/model-card.md) that it can write words that nobody said, and it mishears names above all. So:
- a person listens to it once, and corrects the names;
- `"checked": true` in the record `words` only after that;
- a fact out of a recording is said by the speaker, its source is the recording, and it waits for a person's yes (`mementa.py propose --help`).

**Typed letters and printed captions.** `python3 mementa.py tools get reading --by "Rosa"`, then `python3 mementa.py read all`. On a Mac it is Apple's own reader, elsewhere [Tesseract](https://github.com/tesseract-ocr/tesseract) (Apache 2.0). Print and typewriters work well. When it is not sure, it leaves the picture out.

**PDF and Word files.** They go into `originals/letters` and open from their page. Mementa reads the words of a Word file (`.docx`) by itself. For a PDF, read it with a yes and write its words with the record `words`. An old `.doc` file has to be saved as `.docx` or PDF first.

**A letter by hand.** The programs above mostly fail with old handwriting. [Transkribus](https://www.transkribus.org/) is made for it, but your pages go to its servers. An AI can try too: with a yes, read the scan and write the words with the record `words`. Write `[?]` for a word that you cannot read. Never fill it in. Read it to the person once.

**A date in the corner of a film.** With the tools `film` and `reading`: `python3 mementa.py dates all`. It looks at stills through the film; a date counts only when two of them agree. Then it waits for a person, because the clocks of old cameras were often wrong: ask whether the season fits. A tape that was copied to a disc has the day of the copy in the file; Mementa does not use it.

**The scenes of a film.** `python3 mementa.py film all` finds where a new scene begins, puts a picture for each on the page, and makes a copy that every browser plays. The film itself stays as it is.

**One long film with many days in it.** Do not cut the original. Write who is in it with `"t0"`, the second where they come in.
