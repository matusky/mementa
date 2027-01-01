# New photos wait until you have looked

New photos and films are not on the pages at once. Only the person who added them sees them, on the page **New photos**. They look through them, and press **Show them to the family**. Until then nobody else finds a page, a number, a name, or a question about them.

## What you do

1. Add photos, on the page or with `mementa.py add --by "Rosa"`. Then open the site (`mementa.py serve`). While photos wait for you, it says so at the top: press **Look through them**.
2. Is a program allowed to help, and did it mark some? Those come first, one by one: **Keep private** or **Everybody can see it**.
3. Name the faces, if you said yes to that (`docs/FACES.md`). Only you are asked. Somebody new whom you name here waits with the photo.
4. Look through all of them. Tap one to see it large or to keep it private. Then press the button.

Every tap is kept at once. You can stop and come back. **Take it back** closes the last ones again, until Mementa stops. What you keep private is on the page "Hidden photos", for you alone. You can show it there later.

- **No passcode in your family?** Then new photos wait for whoever is at the computer, and the step is the same. What is kept private is then on "Hidden photos" for whoever is at the computer. Only the questions about faces need a sign-in.
- **Old photos change for nobody.** What was in the archive before this version stays as it was.
- **Letters, documents, recordings, and a family tree do not wait.** A photo of a letter that you add among the photos does.
- **Two people add the same photo?** Each has their own, with their own file name and the names that they gave, and neither is told about the other. When one of them shows theirs, the family sees that one. Did the other keep theirs private? It stays private, with its name and words. Only its person reads, on "Hidden photos", that the family sees the same picture from somebody else. When both show it, it is on the pages once, with the names and words of both. Each can still take their own back: then the other one stays. Somebody hides the photo later with `hold`? That hides it for everybody, also when both had shown it. A person who had not shown theirs yet can still do so.
- The passcode is for the pages. It does not lock the folder: whoever can open the files of the archive can see a photo that waits, and so can an AI that works there. Your AI is told not to.

## Programs that can mark photos

Both are off until you say yes, one yes for each. They run on this computer and send nothing. **No mark means nothing:** every new photo waits for you, marked or not, and no program ever opens one. They miss some, so look through all of them.

A photo with a mark stays with you until you say who may see it. So does one that the program could not read.

### Papers, hospitals, bathrooms: `papers`

```
python3 mementa.py tools get papers --by "Rosa"
python3 mementa.py allow papers yes --by "Rosa"
```

- It marks a photo with much text in it: a letter, a form, a receipt, a card, a screen. **PP-OCRv3** finds where text stands; it does not read it. [Apache 2.0](https://github.com/opencv/opencv_zoo/tree/main/models/text_detection_ppocr). [Its paper](https://arxiv.org/abs/2206.03001) says that it learned from 68,000 photos and 59,000 made pictures with text. The photos came from Baidu image search and from public collections, such as LSVT and RCTW-17.
- We tried it on five made-up papers, a made-up film with a letter in it, and more than 160 other pictures: our samples and a made-up family. It marked the papers, the film, and the one telegram of the sample, and nothing else. It is not tried on real papers of a family. A passport in a hand, or a card far away, can be missed.
- On a Mac it also marks what may be a hospital or a bathroom. That is Apple's own Vision, a part of macOS. Apple does not say what it learned from. On the same pictures it marked nothing, and none of them shows such a place. So we did not test what it finds. On another system this part is missing.

### Sexual pictures: `sexual`

```
python3 mementa.py tools get sexual --by "Rosa"
python3 mementa.py allow sexual yes --by "Rosa"
```

- **What it was made for:** it can mark sexual pictures, and a few cruel ones. **It is not made to find a child in the bath or at the beach, and it can miss some.** Look for those yourself.
- **We could not test what it finds.** We have no such pictures and want none. On more than 160 pictures without anything sexual it marked one, for nothing: a girl beside a record player.
- The program is [image-safety-classifier-s](https://huggingface.co/OwenElliott/image-safety-classifier-s) by Owen Elliott. Its weights have the MIT license; the model that it began from, SwiftFormer, has Apache 2.0. ONNX Runtime, which runs it, is MIT.
- **What it learned from, in its maker's words:** "a proprietary dataset of ~320,000 images scraped from the web", with "real photos, drawings, Rule 34, screenshots, AI generated images, memes, and more". He names no list, and says nothing about the people in them.
- **When does it mark?** It says for each picture which of three kinds is the likeliest: NSFL, NSFW, or SFW ("safe for work"). Everything but SFW gets the mark. We chose no number of our own, because this answer is what its maker measured: on his own pictures it knew 98.4% of the sexual ones, 80.4% of the cruel ones, and it took 2% of the others for one of them. Family photos are other pictures, so these numbers may not hold for yours.
- It is loaded once, from one fixed version, and checked by its checksum.

Of a film the programs look at one picture every four seconds, in a short film at one every second. What lies between is not seen.

**Take a yes back:** `python3 mementa.py allow sexual no --by "Rosa"`. Its marks are gone, also from the history. A photo that it marked, and about which you said nothing yet, stays private until you change that.

**The program is not there, or stops?** Then the photos that it did not look at stay with you. Tap one and say who may see it, get the program, or say no to it.
