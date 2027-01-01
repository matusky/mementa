<img src="mementa/web/icon.svg" alt="" width="56" height="56">

# Mementa

Mementa is one place for your family’s photos, home movies, recordings, letters, and documents. It ties them to your family tree, your stories, and a map. It is free and open source.

**If you loaded Mementa before January 2, 2027, load the new version.** It closes a privacy gap. Paste the line from [mementa.ai](https://mementa.ai) into your AI app again. Your archive stays as it is.

You build the site on your own computer with your own AI app. Then you can keep it at home, or put it on any web host for the whole family: [Where your site can live](docs/HOST.md).

![The first page of the sample archive: faces of the Wright family from edge to edge](docs/sample.jpg)

*The sample. It is made from public photographs of the Wright family of Dayton. They come from the Library of Congress, which knows of no restrictions on them. Mementa has nothing to do with the family or the library.*

## What it does

- **Photos.** See who is in each one, and watch a person grow up through the years.
- **Home movies.** Play your films, with who is in them, when, and where.
- **Places.** See your photos on a map, and add a place with one press.
- **Things and pets.** Give the boat, the first car, or the dog a page of its own, with who had it and its photos. Mementa shows you the animals in your pictures, and you say the names ([how](docs/THINGS.md)).
- **Letters and documents.** Add PDFs, Word files, and scans, and link them to people.
- **Family tree.** Bring one from another program, or build it as you talk.
- **Your own view.** Say which one you are. Your closest people come first, by the names you use: Dad for you, Grandpa Joe for your daughter ([how](docs/LOOKING.md)).
- **Years.** Open a year to see its months and days, and what happened on the same day in other years.
- **Search.** Type a name, a nickname, a place, a year, or a word. It forgives a wrong letter.
- **Stories.** Each story opens with its people, photos, and films.
- **Interviews.** Get one good question at a time, and record the answer.
- **Talk about a photo.** Look at a photo and press Talk. Your voice stays with it.
- **Repair old photos.** Fix dust, scratches, and faded color in a copy.
- **Words from sound and paper.** Turn recordings and typed letters into text.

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

To see one family through the eyes of different relatives, with a made-up family:

```
python3 mementa.py demo two-sides
```

The core needs Python 3.9 or later and nothing else. The sample opens at an address on your own computer.

## Why a family should have this

A family’s history is usually in many places: prints in a box, tapes in a closet, videos on phones, papers in a drawer. Here, a photo leads you to the people in it, and from them to their films, letters, and stories.

Some of your pictures may sit in online accounts. The company that runs an account can change it or close it. This is your own copy, in a folder you can see and back up.

The photos and films stay ordinary files, such as JPEG and MP4, and the records are one SQLite file. The finished site opens in any browser, without Mementa and without the internet, so it does not depend on us.

Start while the people who remember can still tell you. They can say who is in a picture, where it was, and what happened that day.

## What you can count on

- **It says who said so.** Each fact has its source and the person who told it. When your aunts disagree, both are right until you decide.
- **It does not decide who somebody is.** A likely name comes with a question mark. The program never writes a name by itself. Only people do.
- **You choose where it lives.** Files and pages stay on your computer until you put a copy somewhere else. You need no account with Mementa. It does not track you, and it uploads nothing. The company of your AI gets what you tell it and what it opens; it is told to ask you first. [Where your things go](https://mementa.ai/where.html).
- **Nothing is public by itself.** One picture, one yes. A second program checks that nothing else got into a copy for others.
- **Nothing gets lost.** Your files are never changed, and every step can be taken back.

## How you use it

- **Add files.** Drag in files, a folder, or the .zip from Google Takeout or iCloud. Your phone can send photos and videos over the same Wi-Fi. Repeats are skipped.
- **Look first.** New photos and films wait for the person who added them. They look through them, keep some private, and press one button. Then the family sees them. Programs on your computer can mark what may be a paper or a sexual picture, if you say yes. They miss some, so you look at all of them ([how](docs/NEW.md)).
- **Say who it is.** A program on your computer can group faces that look alike. Only the person who added the photos is asked who they are: one name for a whole group, or a tap on a face in an open photo. Mementa may ask "Is this Kate?" and says why ("his parents and sister are in this photo"). The program never writes a name by itself. Anyone using these pages can also add a name to a photo. Names read the way you say them: Aunt Rosa, Grandpa Joe.
- **Say when and where.** Type a place and press the map. If a phone saved the location with a photo, the photo is on the map already.
- **Interviews.** The questions come from your family's own photos, dates, and gaps. The whole recording is kept. You can also print the questions.
- **Words.** The program that writes down speech mishears names, so a person confirms every fact. Typed letters read well. Old handwriting mostly fails.
- **Movies.** A tool can split a film into scenes and read the dates in its corner. It can also copy an old format into one that plays in every browser.
- **Repairs.** A repair is always a copy beside the original. Redrawn faces may not look like the person, and added color is a guess. The copy says so.
- **Where was this taken? (early)** An extra, only if you ask for it. From a folder of photos of one house it draws a plan of the rooms, with a dot where a photo was taken. It leaves out photos and rooms that fit more than one place, but a dot can still be wrong ([how](docs/WHERE.md)).
- **Extra tools.** Faces, speech, reading, film, repair, and the plan of a house need tools from other makers. Your AI adds each one after your yes, and it runs on your computer. The largest is about 1.2 GB.

The bigger tools, with size and license: `python3 mementa.py tools`. More: [Faces](docs/FACES.md), [Things and pets](docs/THINGS.md), [Old films, tapes and letters](docs/READING.md), [Repairing a picture](docs/REPAIR.md), [Where was this taken?](docs/WHERE.md), [Where your site can live](docs/HOST.md), [Free places and programs](docs/FREE.md).

## What it cannot do yet

- We have tried the whole of it only with samples. One part, the order of the likely names, was also measured with the films and photos of one family. No other family has made its own site with it yet.
- We have tried it with Claude on a Mac, but not with Codex or on Windows.
- It needs an AI app that can work on your computer. A normal chat page is not enough.
- The code for a phone or tablet is untested on a real one.
- The copy on a web host is only for looking. New photos, names, and interviews are added on your own computer, and then you upload the copy again.
- We have not yet put a family’s site on a web host behind a lock. The steps come from the hosts’ own guides.
- The early extra **Where was this taken?** has been tried only on made-up houses drawn by a computer, on a Mac. It has not been tried on a real house, on Windows, or on Linux. It cannot do stairs or films. It often misses a room with few photos, and it can put a wall behind big furniture a foot off.

## Help to make it better

1. Say what stopped you, or send a change. Never send your own family's names, pictures or archive file, also not in a report.
2. The core is Python only, with nothing to install; the bigger tools live in `helpers/` and `mementa/tools.py`. Every write goes through `mementa/store.py`.
3. Run `python3 -m unittest discover -s tests` before you send it.

## Licenses

Mementa: [MIT](LICENSE). The bigger tools are not inside and have [their own licenses](LICENSES.md#bigger-tools-not-inside). The font Schibsted Grotesk: SIL Open Font License 1.1. The map: Natural Earth, public domain. The photographs of the sample: no known restrictions, says the Library of Congress; [each one with its page, date and rights line](LICENSES.md).
