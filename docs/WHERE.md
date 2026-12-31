# Where was this taken?

You have a folder of photos from one house: the one you live in, or the one your grandparents sold. Mementa works out where in the house each photo was taken. You get a plan of the rooms, with a dot for each photo whose place passed the tests, and a list of the other photos, each with the reason.

**This is an early extra.** We have tried it only on made-up houses drawn by a computer, and only on a Mac. We have not tried it on a real house, on Windows, or on Linux. It cannot do stairs or films. A dot can be wrong: read [what we measured](#what-we-measured).

Nothing of it is on your computer until you ask for it, and Mementa works the same without it.

## What you need

- A Mac with an Apple chip and macOS 14 or later, or 64-bit Windows or Linux (we have not tried these two). Python 3.11 or later. About 4 GB of free memory.
- About 900 MB on the disk of a Mac for the tool. On Linux it is several times as much, because PyTorch brings the parts for an NVIDIA card. Then about 1 MB for each photo.
- About 30 wide photos of each room, best from two or more different days. Walls, floor, and furniture help. Faces and food do not. A few photos through each open door join the rooms.
- Two sizes that you know, in different rooms if you can: a front door is often 36 inches wide, a kitchen counter 36 inches high, a piano about 58 inches wide.

How long it takes: 112 photos took 4 to 10 minutes on a new, fast Mac (M5 Max) that was busy with other work, and loading the tool took less than a minute on a fast line. An older computer takes longer, and one without an Apple chip or an NVIDIA card much longer; nobody has measured that yet. Your own part, the two sizes, takes about 5 minutes.

## How

```
python3 mementa.py tools get where --by "Rosa"
python3 mementa.py serve
```

Put the photos of the house into one folder of the archive. Then open `/live/house/` at the address that `serve` gives.

1. **Choose the folder.** Then wait. You can close the page.
2. **Show two known sizes.** Say what it is and how long. Choose a photo in which you see both ends and mark them. Choose a second photo, taken from another spot, and mark the same ends. The first size sets the scale. The second is a check: when the two differ by more than 3%, there is no plan. The page names both sizes, and both must be marked again. Another object does not settle it.
3. **Look at the plan.** Press a dot to see its photo and which way the camera looked. Give the rooms their names.

`python3 mementa.py where "<folder>"` does the first step without the page, also for a folder outside the archive.

More photos came? Press **More photos came**. What is finished is kept.

## When a photo gets a dot

Mementa works out each place twice. The second time it uses only the photos of **other days**. When both answers agree within 25 cm and 4 degrees, the dot is black. Within 75 cm and 10 degrees it is an open ring: about here. Two more things must hold: the place stands on at least 150 marks, and the photo belongs to the group that holds the house together. Otherwise the photo stands on the list, with the reason. It may still be right; nobody can tell.

Two answers that agree are not proof. In a room that looks the same from both ends, both can be wrong in the same way. So Mementa also looks for what speaks **against** each place:

- **The photo itself.** What have the other photos seen there that this one should show too? When it shows less than half, it gets no dot. This finds most photos of another house with the same kind of furniture. When the other photos show too little of the same things, nothing can be asked, and it gets no dot either.
- **The room.** When the photos of one day show two different things at one place, or the room fits as well turned round or laid on another room, it is not drawn, and none of its photos gets a dot.
- **No plan for that reason.** The page then says so, shows some photos of each room that it could not tell apart, and says what can help: photos through the open doors, and photos that show what is different, such as a picture on the wall, a lamp, or a window and what is outside. Put them into the same folder and press **More photos came**.
- **What hangs on such a room.** Photos that are joined to the house only through it get no dot.
- **No room around it.** Where no room could be drawn, nothing could be tested, so there is no dot.

When all photos are from one day, the second answer is weaker proof, and the page says so.

## What we measured

All of it on made-up houses drawn by a computer, where the right answer is known. No real house yet.

An earlier version without the tests against each place failed: in a house with a hall that has twin ends it gave 60 dots, and 29 of them were false, up to 12 meters off. We then added the tests, and made two new houses after that:

| House | Photos | Dots | False | Rooms drawn |
|---|---|---|---|---|
| Ordinary, four rooms, 5 photos of another house among them | 118 | 87 | 0 | 4 of 4, one wall 3 inches off, the others within 2 |
| A hall with twin ends and two bedrooms that are each other turned round, 5 photos of another house | 127 | **0** | 0 | 0 of 5 |

So a house with rooms that look alike can get no plan at all, also for its other rooms. In that second house 51 of the 98 places were false before the tests. Two houses are a small sample. A false dot can still happen.

## What it does badly

Expect less from a real house than from the made-up ones.

- **Few photos of a room.** With about ten, a room is often missing, or its photos get no dot.
- **A wall that no photo shows.** When one wall is missing, Mementa puts it where the next room ends (a dotted line, right within about 4 inches). When two are missing, the room is not drawn.
- **Photos without a date in the file**, such as scans and pictures from a chat. They get no dot when the others have dates. When none has a date, the check is weaker.
- **Close-ups, plain walls, mirrors, and big windows.** There is nothing to find again.
- **A house that changed.** New wallpaper and other furniture between two visits look like another house.
- **Two rooms that look the same, or a room with twin ends.** They get no plan and no dots.
- **A wall behind large furniture.** The front of a piano or a wardrobe can be taken for the wall. That put one wall a foot off in a test.
- **Doors and windows** can be missing, and are often drawn an inch or two too narrow.
- **One floor, square corners.** No stairs, slanted walls, or round rooms, and no height of the ceiling.
- **Photos only, no films.** Photos from an iPhone (HEIC) can be read only on a Mac.
- **Macs with an Intel chip, and Linux on ARM:** the package of COLMAP does not exist for them.

## What stays private

- Everything runs on this computer, without the internet. The programs that see your photos cannot open a connection.
- It does not look at faces.
- Small copies of the photos, the marks, and the plan lie in the folder `where` of your archive. No page of the archive shows them, and they are in no copy for a web host or for the public. Throw the folder `where` away and they are gone; your photos stay as they are.
- A plan of a home, with who stood where, is more private than one photo. Think before you hand it on.

## Whose work it is

[ALIKED](https://github.com/Shiaoming/ALIKED) finds marks in a photo, [LightGlue](https://github.com/cvg/LightGlue) finds them again in others, and [COLMAP](https://github.com/colmap/colmap) works out where the cameras stood. Your computer loads each from its maker. The ready-made package of COLMAP is **BSD, with GPL parts**. It is not in Mementa. Mementa starts it as a separate program. Whether that is enough to keep the two licenses apart is a question for a lawyer, and it is not settled.
