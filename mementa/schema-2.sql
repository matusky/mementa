-- Since version 2. An archive of version 1 gets these when it is opened.
-- what a recording or film is about from the second t0 on: a question that was asked, or a picture that somebody talks about. Neither of them: a new scene of a film.
CREATE TABLE mark(id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES item(id), t0 REAL NOT NULL, about_id TEXT REFERENCES item(id), question TEXT, said_by TEXT NOT NULL);
-- a picture that was made out of another one: a repaired copy. faces: a program drew faces again. color: a program guessed the colors.
CREATE TABLE made(id TEXT PRIMARY KEY, item_id TEXT NOT NULL UNIQUE REFERENCES item(id), from_id TEXT NOT NULL REFERENCES item(id), how TEXT NOT NULL, faces INTEGER NOT NULL DEFAULT 0, color INTEGER NOT NULL DEFAULT 0, said_by TEXT NOT NULL, CHECK(item_id <> from_id));
CREATE INDEX a7 ON mark(item_id, t0); CREATE INDEX a8 ON mark(about_id); CREATE INDEX a9 ON made(from_id);
