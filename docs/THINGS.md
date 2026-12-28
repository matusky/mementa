# Things and pets

A family remembers more than people and places: the boat, the first car, a ring, the dog. Each can have a page of its own.

**A thing** has a name, a few words about what it is, who had it and when, where it is now, its stories, and its pictures through the years.

Swipe a picture or drag it with the mouse, use the arrows (or the arrow keys), or drag the slider to move through the years. The date and the people change with the picture. Open a picture or story and come back to the same spot. Stories can name the pet or thing directly, or include a picture or letter linked to it. Possible matches stay separate.

**A pet** has the same page, with a birth and a death. It is never in the family tree and never in words such as aunt or cousin. "Whose" takes the place of parents.

See it in the sample: `python3 mementa.py demo`, then **Things** in the menu. It is there only when something is in it.

## On the page

While `python3 mementa.py serve` runs, open a picture and press **What's in this?**. Type a name. If the archive knows it, one press adds it. If not, say whether it is a person, a thing, or a pet, and it is made with only that name. "Not in it" takes it out again.

Somebody else knows which dog it is? Press **A pet, but I do not know which**. The picture then waits on the page below.

No program names a thing or a pet. A person says it.

## Which pet is this?

The page shows pictures that look alike. It starts with the group that can save the most work. The names are in order of how likely they seem. That order is a guess.

- Tap any picture that doesn’t belong. It will come up on its own later.
- Tap a name or choose **New name**. **Not our pet**, **Not an animal**, and **Not sure** are answers too.
- For **More than one pet**, choose the names. Under each picture, keep only the ones that fit. Leave a picture blank to answer later.
- **Back** undoes the last answer, even after you reload or restart. If you changed an answer, Back restores the old one. Names added by hand stay.
- **Stop here** shows the saved answers. Tap one to change it. Each answer keeps the name of the person who gave it.

If someone else answers the same question first, reload to see their answer before you change it.

### Finding the cats and dogs

On a Mac, a small program can look for them. It uses Apple's own Vision, which is part of the Mac.

```
python3 mementa.py tools get animals --by "Rosa"
python3 mementa.py pets find
python3 mementa.py serve
```

- No picture leaves the computer, and nothing is loaded. The first line only makes the program ready; it needs Apple's command line tools (`xcode-select --install`).
- It knows only cats and dogs. It misses some, and it takes a toy for a dog now and then. In a film it looks once every six seconds, in a very long one less often.
- Every pair in a group has to look alike. Pictures from different days or without a date need a closer match. Two animals in the same picture stay separate.
- `pets find` can run again after new pictures came. It looks only at what is new, and no answer is lost. `pets forget` throws away what it saw; the names stay.

On another system this part is left out. There, and for a horse or a bird, press **Choose pictures with pets** on the same page, then every picture with a pet in it. Then you name them in the same way, but without the cut-outs and the likeness.

## What else is worth a page?

This page lists things that stand in at least three pictures, films, letters, or stories: a car, a boat, a piano, a house, a sewing machine. It finds them by the words in titles, notes, folder names, letters, recordings, and stories. When `pets find` has run, it also uses what that program noted in the pictures.

These are guesses. Nothing starts selected. Pick the pictures, letters, recordings, and stories that belong together. Give the page a name and press **Make a page**, or press **No**. Find **Take it back** under **Your answers**. If someone has added to the page, it stays.

It never makes a page by itself. It knows English words only, from the list in `mementa/worth.py`. It cannot tell one car from another: when the family had three, take the pictures of one, and make the others with **What's in this?**.

## In a file

```json
{"said_by": "Rosa", "records": [
  {"do": "thing", "as": "@boat", "name": "The Lina", "what": "a wooden rowing boat"},
  {"do": "whose", "thing": "@boat", "person": "Max Example", "date": "1950 to 1971"},
  {"do": "thing fact", "thing": "@boat", "kind": "home", "text": "In Rosa's barn"},
  {"do": "tag", "item": "photos/box 1/12.jpg", "thing": "@boat"},

  {"do": "pet", "as": "@rex", "name": "Rex", "what": "a brown dog"},
  {"do": "whose", "thing": "@rex", "person": "Max Example"},
  {"do": "thing fact", "thing": "@rex", "kind": "birth", "date": "about 1962"}
]}
```

- `kind` in a thing fact: birth, death, made, bought, home (where it is or was), gone, note, or your own word.
- A story takes `"things": ["@boat"]` beside its people.
- `portrait`, `name`, and `rename` take `"thing"` in place of `"person"`.
- Two records for one boat: `{"do": "same thing", "keep": "<id>", "gone": "<id>"}`.
- `{"do": "animal", "items": ["photos/box 1/12.jpg"]}`: there is a pet in it, and "Which pet is this?" asks which one.
- `hold`, `release`, `wrong`, and `undo` work as for everything else.

## Who sees it

A thing stands where its nearest owner stands. The boat of your grandfather is on your side; the car of your brother-in-law's parents is not. Without an owner, the people in its pictures decide. A copy for one person holds only the things of their side, and drops the owners who are not on it. The free words about a thing are not changed, so they can still name anybody.

A picture with only a dog in it, and no person named, is still on no side.

For strangers, a thing is like a person: its name needs a yes, and so does each fact. A picture that goes out names only the things that have a yes.
