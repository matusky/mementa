# Mementa

A private family archive that your AI builds on your own computer. Photos, films, letters, recordings and the family tree go in one place, with who said what.

![The first page of the sample archive: faces of the Wright family from edge to edge](docs/sample.jpg)

*The sample. It is made from public photographs of the Wright family of Dayton. They come from the Library of Congress, which knows of no restrictions on them. Mementa has nothing to do with the family or the library.*

## Keep the names with the pictures

You may have boxes of photos and a relative who can still name the people in them. The people who know the names will not always be here, so the best time to ask is now.

Your other pictures may sit in online accounts. Somebody else runs those accounts and can close or change them. It helps to have your own copy, in a folder you can see and copy.

Mementa helps your AI build that folder with you. The pictures stay ordinary files, such as JPEG and MP4, and the records are one SQLite file. The finished pages open in any browser, without Mementa and without the internet.

Every fact keeps its source and the name of the person who said it. Someone who opens the folder years from now can see who is in a photo, and also how your family knew.

## Start

Give this one line to an AI that can work on your computer, such as Claude Code or Codex:

> Read the instructions at https://mementa.ai/start, help me make our family archive on this computer, and give me the link that opens it.

You have this folder already? Then the line is:

> Read START.md in this folder, help me make our family archive on this computer, and give me the link that opens it.

Your AI does the sorting, the typing and the building. You say who that is, and what happened next.

To see the sample first:

```
python3 mementa.py demo
```

The core needs Python 3.9 or later and nothing else. The sample opens at an address on your own computer.

## What you can count on

- **It says who said so.** Each fact has its source and the person who told it. When your aunts disagree, both are right until you decide.
- **It does not guess.** A face without a name is a question, not a name.
- **Files and pages stay on your computer.** No account, no upload, no tracking. The company of your AI gets what you tell it and what it opens; it is told to ask you first. [Where your things go](https://mementa.ai/where.html).
- **Nothing is public by itself.** One picture, one yes. A second program checks that nothing else got into a copy for others.
- **Nothing gets lost.** Your files are never changed, and every step can be taken back.

## What it does

- **Add your pictures.** Drag in photos, a folder, or the .zip from Google Takeout or iCloud. Your phone can send pictures over the same Wi-Fi. Repeats are skipped.
- **Put names to faces.** A program on your computer groups faces that look alike. It gives no names. You say who each person is, or "I do not know."
- **Talk about a photo.** You see one photo and one large button, Talk. Your voice is kept with that photo and your name, so nobody has to type.
- **Interview a relative.** It asks one question at a time from your family's photos, dates, and gaps, then follows up. It keeps the whole recording. You can print the questions.
- **Find the words in recordings.** It writes down what people say, line by line. Press a line to hear it. It mishears names, so a person confirms every fact.
- **Repair old pictures.** It fixes dust, scratches, and faded color in a copy. It marks redrawn faces, which may not look like the person, and added color, which is a guess.
- **Read films and letters.** It splits films into scenes and reads the dates in their corners. It reads typed letters and captions, but old handwriting mostly fails.
- **Choose your tools.** Faces, speech, and repair are separate tools from their makers. Each is added after your yes and runs on your computer. The largest is about 1.2 GB.

The bigger tools, with size and license: `python3 mementa.py tools`. More: [Faces](docs/FACES.md), [Old films, tapes and letters](docs/READING.md), [Repairing a picture](docs/REPAIR.md), [Free places and programs](docs/FREE.md).

## What it cannot do yet

- We have tried it only with samples. No family has made its own archive with it yet.
- We have tried it with Claude on a Mac, but not with Codex or on Windows.
- It needs an AI app that can work on your computer. A normal chat page is not enough.
- The code for a phone or tablet is untested on a real one.
- Relatives in other houses cannot open it.

## Help to make it better

1. Say what stopped you, or send a change. Never send your own family's names, pictures or archive file, also not in a report.
2. The core is Python only, with nothing to install; the bigger tools live in `helpers/` and `mementa/tools.py`. Every write goes through `mementa/store.py`.
3. Run `python3 -m unittest discover -s tests` before you send it.

## Licenses

Mementa: [MIT](LICENSE). The bigger tools are not inside and have [their own licenses](LICENSES.md#bigger-tools-not-inside). The font Schibsted Grotesk: SIL Open Font License 1.1. The map: Natural Earth, public domain. The photographs of the sample: no known restrictions, says the Library of Congress; [each one with its page, date and rights line](LICENSES.md).
