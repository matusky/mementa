# Mementa

A private family archive that your AI builds on your own computer. Photos, films, letters, recordings and the family tree go in one place, with who said what.

![The first page of the sample archive: faces of the Wright family from edge to edge](docs/sample.jpg)

*The sample. It is made from public photographs of the Wright family of Dayton. They come from the Library of Congress, which knows of no restrictions on them. Mementa has nothing to do with the family or the library.*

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

It needs Python 3.9 or later and nothing else, and opens at an address on your own computer.

## What you can count on

- **It says who said so.** Each fact has its source and the person who told it. When your aunts disagree, both are right until you decide.
- **It does not guess.** A face without a name is a question, not a name.
- **Files and pages stay on your computer.** No account, no upload. Your AI is told to ask before it opens a picture or a letter, because opening it sends it to the company that runs the AI. Names and stories that you tell your AI go there too. Mementa cannot lock a file away from an AI app; the app's own permission settings do that.
- **Nothing is public by itself.** One picture, one yes. A second program checks that nothing else got into a copy for others.
- **Nothing gets lost.** Your files are never changed, and every step can be taken back.

## What goes in

Photos with their dates and places, films, letters, recordings, a tree from any program (GEDCOM), and what Google Photos knows (Google Takeout).

## What it cannot do yet

No family has made its own archive with it yet. It was tried with Claude on a Mac; its tests run on Linux; Windows and other AIs were not tried. It finds no faces and writes down no speech by itself: see [Faces](docs/FACES.md) and [Old tapes and letters](docs/READING.md).

## Help to make it better

1. Say what stopped you, or send a change. Never send your own family's names, pictures or archive file, also not in a report.
2. Python only, with nothing to install. Every write goes through `mementa/store.py`.
3. Run `python3 -m unittest discover -s tests` before you send it.

## Licenses

Mementa: [MIT](LICENSE). The font Schibsted Grotesk: SIL Open Font License 1.1. The map: Natural Earth, public domain. The photographs of the sample: no known restrictions, says the Library of Congress; [each one with its page, date and rights line](LICENSES.md).
