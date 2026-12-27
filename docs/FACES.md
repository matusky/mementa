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

Then open **Who is this?** on the page. Press a face that is somebody else, and it leaves the group. When a group looks like somebody who has a name already, the page asks "It is ...?" and waits for a person. `faces find` can run again after new pictures came.

It is often wrong with children, with brothers and sisters, and with pictures many years apart. It would rather make two groups of one person than one group of two.

## The groups of another program

Google Photos has often grouped the faces already; its export brings those names as labels that wait for a person. For any other program, an AI can write this file:

```json
{"program": "name of the program", "faces": [
  {"item": "photos/box 1/12.jpg", "group": "3", "box": [0.31, 0.2, 0.11, 0.17]}
]}
```

`box` is left, top, width and height of the face as parts of the picture, from 0 to 1. Then `python3 mementa.py faces faces.json`. To give a name: the page, or the record `{"do": "who", "label": "<id>", "person": "<person>"}`.
