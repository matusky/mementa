# Finding faces with a program

A program on your computer can find the faces in your pictures and put those that look alike together. It gives groups, and it may ask "Is this Kate?" **The program never writes a name by itself.** The page with these questions is only for the person who added the photos. Anyone using the pages can also add a name to a photo, for example with "What's in this?".

## Before you say yes

- Nothing leaves the computer. The measurements lie in `cache/faces` of the archive.
- **You can take the yes back at any time:** `mementa.py allow faces no --by "Rosa"`, or `mementa.py faces forget`. Both do the same. The measurements, the groups, and the answers "Not family" are gone, also from the history, and `undo` does not bring them back. The questions stop. Names that people gave stay, and with them the place of the face on the photo. A backup that you made before still has the groups. Delete it if it should not.
- The groups, the faces without a name, and the page that asks are only for the person who added those photos. Everybody else's pages do not show them and have no link to them. Names that were given are on the pages for the whole family, as soon as the photo is.
- The passcode for this is for the pages. It is no lock on the files: whoever can open the folder of the archive can read what is in it, and so can an AI that works there.
- The groups, the measurements, the passcodes and the faces without a name are not in a copy for a web host (`docs/HOST.md`). Names that were given are in it.
- A measured face is a special kind of private data. In some places the law asks for the yes of the person. Look at the law for your use.
- **YuNet** only finds where a face is. [MIT license](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet). It learned from the collection [WIDER FACE](https://github.com/ShiqiYu/libfacedetection.train).
- **SFace** says how alike two faces are. [Apache 2.0](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface). [Its paper](https://arxiv.org/abs/2205.12010) names the collections that it learned from: CASIA-WebFace, VGGFace2 and MS-Celeb-1M, faces that were taken from the internet for research. Microsoft [took MS-Celeb-1M down](https://exposing.ai/msceleb/) in 2019.

So neither model is inside Mementa. When you say yes, they are loaded from the OpenCV Zoo and checked by their checksum. Would you rather not use SFace? Then use the groups that Google Photos or another program made (below).

## How

```
python3 mementa.py tools get faces --by "Rosa"
python3 mementa.py allow faces yes --by "Rosa"
python3 mementa.py account "Rosa" --photos all
python3 mementa.py faces find
python3 mementa.py serve
```

The third line says that Rosa added all photos of which nobody has said it yet. For one folder write `--photos "photos/box 1"`; for new ones `mementa.py add --by "Rosa"`. New photos wait until that person has looked through them, and the questions come in that step (`docs/NEW.md`). Who signs in on the page and adds photos there needs none of this: Mementa knows who it was, and looks for the faces by itself afterwards.

**Sign in.** On the page press **Sign in**. A person who is new writes a name and chooses a passcode. Anybody at the pages can take a name that is free, so Mementa gives such an account no photos with `--by` or `--photos` before the person who keeps the archive said yes: `mementa.py account "Rosa" --yes`. A sign-in lasts until "Sign out" or until Mementa stops. For somebody who has photos already, or who forgot the passcode, `mementa.py account "Rosa"` prints a link that works once. The passcode is kept as a checksum, never as the word itself.

**Who is this?** One question for each group of faces. Press a face that is somebody else, and it leaves the group. Press the person, or "Somebody else" for the list of everybody. **Not one person** makes smaller groups. **Not in the family** and **Not sure** are answers too. **Take back** undoes the last one.

**Name the faces.** It stands under each photo that you added and showed to the family. Every face has a box: a name, a name with a question mark that is only a guess, or "Who?". Tap a face and choose a name or write a new one. Tap a face without a box to add it. **The names are right** says yes to every guess on this photo. **Undo** takes the last step back.

It is often wrong with children, with brothers and sisters, and with pictures many years apart. It would rather make two groups of one person than one group of two.

## Who may it be?

Mementa does not decide. A likely name is a question until a person says yes. It puts the people in a good order. Up to three stand first, each with the reason:

- **The face looks alike**: like the faces that somebody has named.
- **"His parents and sister are in this photo."** The closest family of a person is there, and he is not named yet. Two parents and two of their three children in a Christmas picture: the third child comes first.
- **"In other pictures of that time"**: he is in pictures of the same day.
- **"Is named for this photo"**, and no face there has the name yet.

A reason is not a proof, and nothing is written until a person presses. Who was not born yet, or was dead, or is seen beside the face, stands at the end of the list, under a button. Nobody is left out.

We have tried the whole of Mementa only with samples. This one part, the order of the likely names, was also measured with the films and photos of one family. Names that a person had given were hidden, and pictures were tried that the order had not learned from. For somebody who has other named faces, the first one was right in 96 of 100, and the likeness alone was a little better (98). For somebody of whom no face has a name yet, likeness can say nothing: there the family put the right one first in 37 of 100, and under the first three in 60. When others in the picture had names, it was 51 and 76. One family is not every family: look at the face, not at the order.

## One way to name everybody

Everywhere the same two lines. Large: what the person who looks calls them. Small: the full name, and how they are related.

> **Aunt Rosa**
> Rosa Example, your mother's sister

The large name is their own word when they gave one ("Grandpa Joe"). Else it is made from the tree: "Aunt" and "Uncle" with the first name, also by marriage; the first name alone for cousins, sisters, brothers and children. Where nothing is known, it is the full name. Another person who looks sees other words.

**Someone new**: only the name is needed. "Greta is the cousin of Mom" can be said although nobody knows Greta's parents. It is written down as it was told, and nobody in between is made up. A person who was added can be taken out again while Mementa runs, and with `mementa.py undo` later.

## The groups of another program

Google Photos has often grouped the faces already; its export brings those names as labels that wait for a person. For any other program, an AI can write this file:

```json
{"program": "name of the program", "faces": [
  {"item": "photos/box 1/12.jpg", "group": "3", "box": [0.31, 0.2, 0.11, 0.17]}
]}
```

`box` is left, top, width and height of the face as parts of the picture, from 0 to 1. Then `python3 mementa.py faces faces.json`. To give a name: the page, or the record `{"do": "who", "label": "<id>", "person": "<person>"}`.
