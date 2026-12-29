-- Since version 5: "Which pet is this?" and "What else is worth a page?". An older archive gets these when it is opened. Nothing of it goes onto the pages: only the names that a person gives do.
-- one question: an animal, seen on one day. found_by: the program that saw it, or the person who marked the picture. alone: a person took it out of a group, so it is asked by itself.
-- answer: 'pet' (which one: animal_pet), 'not ours', 'no animal', 'not sure'. at: the answers in their order, for the way back.
CREATE TABLE animal(id TEXT PRIMARY KEY, what TEXT NOT NULL DEFAULT 'animal' CHECK(what IN ('cat','dog','animal')), found_by TEXT NOT NULL CHECK(length(found_by) > 0), alone INTEGER NOT NULL DEFAULT 0,
  answer TEXT CHECK(answer IN ('pet','not ours','no animal','not sure')), said_by TEXT, at INTEGER, CHECK((answer IS NULL) = (said_by IS NULL)), CHECK((answer IS NULL) = (at IS NULL)));
-- where it is: a part of a picture (box, as in item_person), or of a film at the second t0. known: the name of this sight in cache/animals, for the likeness
CREATE TABLE animal_in(id TEXT PRIMARY KEY, animal_id TEXT NOT NULL REFERENCES animal(id), item_id TEXT NOT NULL REFERENCES item(id), t0 REAL, box TEXT, known TEXT UNIQUE);
-- a person said which pet it is. made: the "it is in this picture" (item_thing) came with this answer, and goes with it
CREATE TABLE animal_pet(id TEXT PRIMARY KEY, in_id TEXT NOT NULL REFERENCES animal_in(id), thing_id TEXT NOT NULL REFERENCES thing(id), made INTEGER NOT NULL DEFAULT 0, UNIQUE(in_id, thing_id));
-- a kind of thing that stands in many pictures or stories, and what a person said to a page for it
CREATE TABLE worth(id TEXT PRIMARY KEY, word TEXT NOT NULL UNIQUE, answer TEXT NOT NULL CHECK(answer IN ('page','no')), thing_id TEXT REFERENCES thing(id), said_by TEXT NOT NULL CHECK(length(said_by) > 0), CHECK((answer = 'page') = (thing_id IS NOT NULL)));
CREATE INDEX d1 ON animal_in(animal_id); CREATE INDEX d2 ON animal_in(item_id); CREATE INDEX d3 ON animal_pet(in_id); CREATE INDEX d4 ON animal_pet(thing_id);
