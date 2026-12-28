# Finding faces with a program

A program on your computer can find the faces in your pictures and put those that look alike together. It gives **groups, never names**. A person says who it is.

## Before you say yes

- Nothing leaves the computer. The measurements lie in `cache/faces` of the archive; `mementa.py faces forget` throws them away, and the names that people gave stay.
- A measured face is a special kind of private data. In some places the law asks for the yes of the person. Look at the law for your use.
- **YuNet** only finds where a face is. [MIT license](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet). It learned from the collection [WIDER FACE](https://github.com/ShiqiYu/libfacedetection.train).
- **SFace** says how alike two faces are. [Apache 2.0](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface). [Its paper](https://arxiv.org/abs/2205.12010) names the collections that it learned from: CASIA-WebFace, VGGFace2 and MS-Celeb-1M, faces that were taken from the internet for research. Microsoft [took MS-Celeb-1M down](https://exposing.ai/msceleb/) in 2019.

So neither model is inside Mementa. When you say yes, they are loaded from the OpenCV Zoo and checked by their checksum. Would you rather not use SFace? Then use the groups that Google Photos or another program made (below).

## How

```
python3 mementa.py tools get faces --by "Rosa"
python3 mementa.py allow faces yes --by "Rosa"
python3 mementa.py faces find
python3 mementa.py serve
```

Then open **Who is this?** on the page. Say once who you are, so that the names are the ones you use. Press a face that is somebody else, and it leaves the group. Press the person, or "Somebody else" for the list of everybody. `faces find` can run again after new pictures came.

It is often wrong with children, with brothers and sisters, and with pictures many years apart. It would rather make two groups of one person than one group of two.

## Who may it be?

Mementa does not guess. A face without a name is a question, not a name. But it can put the people in a good order. Up to three stand first, each with the reason:

- **The face looks alike**: like the faces that somebody has named.
- **"His parents and sister are in this photo."** The closest family of a person is there, and he is not named yet. Two parents and two of their three children in a Christmas picture: the third child comes first.
- **"In other pictures of that time"**: he is in pictures of the same day.
- **"Is named for this photo"**, and no face there has the name yet.

A reason is not a proof, and nothing is written until a person presses. Who was not born yet, or was dead, or is seen beside the face, stands at the end of the list, under a button. Nobody is left out.

How well it does this was measured with the films and photos of one family. Names that a person had given were hidden, and pictures were tried that the order had not learned from. For somebody who has other named faces, the first one was right in 95 of 100, and the likeness alone was a little better (98). For somebody of whom no face has a name yet, likeness can say nothing: there the family put the right one first in 37 of 100, and under the first three in 60. When others in the picture had names, it was 50 and 76. One family is not every family: look at the face, not at the order.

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
