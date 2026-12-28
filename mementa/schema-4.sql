-- Since version 4: things and pets. An older archive gets these when it is opened.
-- kind 'thing': a car, a boat, a ring, a table. kind 'pet': it has a name and a page like a person, and is never in the family tree.
CREATE TABLE thing(id TEXT PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'thing' CHECK(kind IN ('thing','pet')), name TEXT NOT NULL, what TEXT, portrait TEXT REFERENCES item(id), said_by TEXT NOT NULL CHECK(length(said_by) > 0), sees TEXT NOT NULL DEFAULT 'family' CHECK(sees IN ('held','family','public')));
CREATE TABLE thing_name(id TEXT PRIMARY KEY, thing_id TEXT NOT NULL REFERENCES thing(id), name TEXT NOT NULL, said_by TEXT NOT NULL);
-- one fact. kind 'whose': person_id had it, date says from when to when. The others: birth, death, made, bought, home (where it is or was), gone, note, ...
CREATE TABLE thing_fact(id TEXT PRIMARY KEY, thing_id TEXT NOT NULL REFERENCES thing(id), person_id TEXT REFERENCES person(id), kind TEXT NOT NULL, date TEXT, place TEXT, text TEXT,
  sure TEXT NOT NULL DEFAULT 'told' CHECK(sure IN ('record','told','maybe')), source_id TEXT NOT NULL REFERENCES source(id), said_by TEXT NOT NULL CHECK(length(said_by) > 0),
  sees TEXT NOT NULL DEFAULT 'family' CHECK(sees IN ('held','family','public')), CHECK((kind = 'whose') = (person_id IS NOT NULL)));
-- it is in this picture, or in this film from the second t0 on. A person says so, never a face program.
CREATE TABLE item_thing(id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES item(id), thing_id TEXT NOT NULL REFERENCES thing(id), t0 REAL, box TEXT, sure TEXT NOT NULL DEFAULT 'told' CHECK(sure IN ('told','maybe')), said_by TEXT NOT NULL CHECK(length(said_by) > 0), UNIQUE(item_id, thing_id));
CREATE TABLE story_thing(id TEXT PRIMARY KEY, story_id TEXT NOT NULL REFERENCES story(id), thing_id TEXT NOT NULL REFERENCES thing(id), UNIQUE(story_id, thing_id));
CREATE INDEX c1 ON thing_fact(thing_id); CREATE INDEX c2 ON thing_fact(person_id); CREATE INDEX c3 ON item_thing(thing_id); CREATE INDEX c4 ON story_thing(thing_id);
