# Things and pets

A family remembers more than people and places: the boat, the first car, a ring, the dog. Each can have a page of its own.

**A thing** has a name, a few words about what it is, who had it and when, where it is now, its stories, and its pictures through the years.

**A pet** has the same page, with a birth and a death. It is never in the family tree and never in words such as aunt or cousin. "Whose" takes the place of parents.

See it in the sample: `python3 mementa.py demo`, then **Things** in the menu. It is there only when something is in it.

## On the page

While `python3 mementa.py serve` runs, open a picture and press **What's in this?**. Type a name. If the archive knows it, one press adds it. If not, say whether it is a person, a thing, or a pet, and it is made with only that name. "Not in it" takes it out again.

No program names a thing or a pet, and none guesses one from a picture. A person says it.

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
- `hold`, `release`, `wrong`, and `undo` work as for everything else.

## Who sees it

A thing stands where its nearest owner stands. The boat of your grandfather is on your side; the car of your brother-in-law's parents is not. Without an owner, the people in its pictures decide. A copy for one person holds only the things of their side, and drops the owners who are not on it. The free words about a thing are not changed, so they can still name anybody.

A picture with only a dog in it, and no person named, is still on no side.

For strangers, a thing is like a person: its name needs a yes, and so does each fact. A picture that goes out names only the things that have a yes.
