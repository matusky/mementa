-- One private SQLite file. Every id is random and says nothing about its row.
-- sees: who may see a row. 'family' = the private site. 'held' = nobody, not even the private site. 'public' = may be in a public copy.
-- Nothing is ever 'public' by itself: see mementa/public.py.
CREATE TABLE change(id INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, why TEXT NOT NULL, undoes INTEGER REFERENCES change(id), undone_by INTEGER REFERENCES change(id));
CREATE TABLE change_row(change_id INTEGER NOT NULL REFERENCES change(id), seq INTEGER NOT NULL, tbl TEXT NOT NULL, row_id TEXT NOT NULL, before TEXT, after TEXT, PRIMARY KEY(change_id, seq)) WITHOUT ROWID;

CREATE TABLE setting(id TEXT PRIMARY KEY, value TEXT NOT NULL, said_by TEXT NOT NULL);

-- where something is known from: a tree file, a letter, a certificate, a talk at the kitchen table
CREATE TABLE source(id TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'told', item_id TEXT REFERENCES item(id), link TEXT, sees TEXT NOT NULL DEFAULT 'family' CHECK(sees IN ('held','family','public')));

-- living: 'unknown' is treated as living everywhere
CREATE TABLE person(id TEXT PRIMARY KEY, name TEXT NOT NULL, living TEXT NOT NULL DEFAULT 'unknown' CHECK(living IN ('yes','no','unknown')), portrait TEXT REFERENCES item(id), said_by TEXT NOT NULL, sees TEXT NOT NULL DEFAULT 'family' CHECK(sees IN ('held','family','public')));
CREATE TABLE other_name(id TEXT PRIMARY KEY, person_id TEXT NOT NULL REFERENCES person(id), name TEXT NOT NULL, said_by TEXT NOT NULL);

-- one fact. kind 'parent' and 'partner' point to another person: other_id is the parent (or partner) of person_id.
-- Two facts that disagree both stay, until a person picks one.
CREATE TABLE fact(id TEXT PRIMARY KEY, person_id TEXT NOT NULL REFERENCES person(id), other_id TEXT REFERENCES person(id), kind TEXT NOT NULL, date TEXT, place TEXT, text TEXT,
  sure TEXT NOT NULL DEFAULT 'told' CHECK(sure IN ('record','told','maybe')), source_id TEXT NOT NULL REFERENCES source(id), said_by TEXT NOT NULL CHECK(length(said_by) > 0),
  picked INTEGER NOT NULL DEFAULT 0, sees TEXT NOT NULL DEFAULT 'family' CHECK(sees IN ('held','family','public')), CHECK((kind IN ('parent','partner')) = (other_id IS NOT NULL)));

-- one photo, film, letter or recording. path is below originals/. The file itself is never changed.
-- date is as much as is known: 1987, 1987-07, 1987-07-14, about 1987 or 1985 to 1990. date_from: camera, google, file name, told.
-- credit and link: who made it or keeps it, and the web page that says so. For a picture that is not the family's own.
CREATE TABLE item(id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('photo','film','letter','recording')), path TEXT NOT NULL UNIQUE, sha256 TEXT NOT NULL UNIQUE, bytes INTEGER NOT NULL,
  title TEXT, note TEXT, date TEXT, date_from TEXT, place TEXT, place_from TEXT, lat REAL, lon REAL, seconds REAL, credit TEXT, link TEXT, missing INTEGER NOT NULL DEFAULT 0, sees TEXT NOT NULL DEFAULT 'family' CHECK(sees IN ('held','family','public')));
CREATE TABLE place(id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE, lat REAL NOT NULL, lon REAL NOT NULL, said_by TEXT NOT NULL);

-- who is in it, wrote it, speaks in it. box: left, top, width, height of the face as parts of the picture. t0: the second in a film or recording.
CREATE TABLE item_person(id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES item(id), person_id TEXT NOT NULL REFERENCES person(id), role TEXT NOT NULL DEFAULT 'in' CHECK(role IN ('in','wrote','speaks','named')), t0 REAL, box TEXT, sure TEXT NOT NULL DEFAULT 'told' CHECK(sure IN ('told','maybe')), said_by TEXT NOT NULL CHECK(length(said_by) > 0), UNIQUE(item_id, person_id, role));

-- a name or a group of faces that a program gave. It stays only a label until a person says who it is.
CREATE TABLE label(id TEXT PRIMARY KEY, system TEXT NOT NULL, text TEXT NOT NULL, person_id TEXT REFERENCES person(id), said_by TEXT, UNIQUE(system, text));
CREATE TABLE item_label(id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES item(id), label_id TEXT NOT NULL REFERENCES label(id), box TEXT, UNIQUE(item_id, label_id));

-- the words of a letter, a film or a recording. by: a person who typed or checked them, or the name of the program that heard them.
CREATE TABLE passage(id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES item(id), n INTEGER NOT NULL, t0 REAL, text TEXT NOT NULL, by TEXT NOT NULL, checked INTEGER NOT NULL DEFAULT 0);

CREATE TABLE story(id TEXT PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL, date TEXT, said_by TEXT NOT NULL CHECK(length(said_by) > 0), written_by TEXT, source_id TEXT REFERENCES source(id), sees TEXT NOT NULL DEFAULT 'family' CHECK(sees IN ('held','family','public')));
CREATE TABLE story_link(id TEXT PRIMARY KEY, story_id TEXT NOT NULL REFERENCES story(id), item_id TEXT REFERENCES item(id), person_id TEXT REFERENCES person(id), CHECK((item_id IS NULL) <> (person_id IS NULL)));

CREATE TABLE question(id TEXT PRIMARY KEY, text TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'open' CHECK(state IN ('open','answered','nobody knows')), answer TEXT, said_by TEXT);

-- asked, and nobody knows: this question does not come back. about: the word that mementa.py questions shows in brackets
CREATE TABLE unknown(id TEXT PRIMARY KEY, row_id TEXT NOT NULL, about TEXT NOT NULL, said_by TEXT NOT NULL, UNIQUE(row_id, about));

-- every yes to 'public', with the person who gave it
CREATE TABLE yes(id TEXT PRIMARY KEY, tbl TEXT NOT NULL, row_id TEXT NOT NULL, said_by TEXT NOT NULL, at INTEGER NOT NULL);
-- where a row came from, so that an import can run again
CREATE TABLE ref(id TEXT PRIMARY KEY, system TEXT NOT NULL, key TEXT NOT NULL, tbl TEXT NOT NULL, row_id TEXT NOT NULL, UNIQUE(system, key));

CREATE INDEX a1 ON fact(person_id); CREATE INDEX a2 ON fact(other_id); CREATE INDEX a3 ON item_person(person_id); CREATE INDEX a4 ON passage(item_id, n); CREATE INDEX a5 ON item_label(label_id); CREATE INDEX a6 ON change_row(row_id);
