# Finding faces with a program

Mementa brings no face program and no model. It takes the answer of any program, as **groups, never as names**: "group 3 is in these 12 pictures". A person then says who group 3 is.

## Why none is inside

The programs are free, but the models are the difficult part. Many of the best known may be used for research only. The model SFace in the OpenCV Zoo has a free license (Apache 2.0), but its makers' paper says that it was trained on collections of faces that were taken from the internet for research; at least one of them has been withdrawn. So we do not hand it out. YuNet, which only finds where a face is and says nothing about who it is, has the MIT license.

A face is also a special kind of private data, and in some countries the law asks for the yes of the person. Look at the license and the law for your use, then choose.

## What the AI does

1. Ask the person: may a program on this computer measure the faces? Say its name, its license, and that nothing leaves the computer. Without a yes, stop.
2. Let it group the faces. Keep its measurements out of the archive, and throw them away afterwards when the person wants that.
3. Give the groups to Mementa:

```json
{"program": "name of the program", "faces": [
  {"item": "photos/box 1/12.jpg", "group": "3", "box": [0.31, 0.2, 0.11, 0.17]}
]}
```

`box` is left, top, width and height of the face as parts of the picture, from 0 to 1.

```
python3 mementa.py faces faces.json
python3 mementa.py questions
```

4. For each group show two or three pictures and ask who it is. Write `{"do": "who", "label": "<id>", "person": "<person>"}`. A group is often wrong for children, and for brothers and sisters: ask for pictures ten years apart separately.

Google Photos and other programs have often grouped the faces already. `takeout` brings those names in the same way: as labels that wait for a person.
