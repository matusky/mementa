# Old films, tapes and letters

First look at `mementa.py status`: what may you look at, and what may you read? Everything below that runs on this computer sends nothing away. Install nothing without a yes.

**Sizes of pictures.** The pages are faster with small pictures. Mementa uses `sips` (is on every Mac) or ImageMagick (`magick`) when it is there. HEIC, TIFF and RAW pictures need one of them to be seen in every browser. A still of a film, and a public copy of a film, need `ffmpeg`.

**Films that no browser plays** (AVI, MPEG, some MOV): make an MP4 beside it and put that in `films`; keep the old file outside the archive or in another folder. `ffmpeg -i old.avi -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a aac new.mp4`

**The words of a recording.** A program on this computer can write them down with their seconds, for example whisper.cpp (MIT license, the models too). Save its `.vtt` or `.srt` under the name of the sound, beside it, before `mementa.py add`; or write them later with the record `words` and `"by": "whisper"`. Programs invent words in silence and in music, and they mishear names above all. So:
- ask the person to read the names, and correct only what they say;
- set `"checked": true` only after a person has listened to it;
- a fact out of a recording is said by the speaker, and its source is the recording.

**A letter by hand.** With a yes, read the scan and write the words with the record `words`. Write `[?]` for a word that you cannot read. Never fill it in. Read it to the person once.

**A date in the corner of a film.** Look at a still every ten seconds or so. A date counts only when two stills close together agree. The clocks of old cameras were often wrong: ask whether the season fits. A tape that was copied to a disc has the day of the copy in the file; Mementa does not use it.

**One long film with many days in it.** Do not cut the original. Write who is in it with `"t0"`, the second where they come in.
