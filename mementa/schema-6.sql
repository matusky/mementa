-- Since version 6: who added which files, and who is asked about the faces in them. An older archive gets these when it is opened.
-- somebody who signs in on the pages of this computer. lock: made from the passcode, which is kept nowhere. code: made from the word in a link that works once, for a new passcode. One of the two is there. known: 1 when the person who keeps the archive made it or said yes to it; 0 when somebody made it on the page
CREATE TABLE account(id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, person_id TEXT UNIQUE REFERENCES person(id), lock TEXT, code TEXT, known INTEGER NOT NULL DEFAULT 0, CHECK((lock IS NULL) <> (code IS NULL)));
-- who added this file. id: the file. Without a row here nobody is asked about the faces in it
CREATE TABLE added(id TEXT PRIMARY KEY REFERENCES item(id), account_id TEXT NOT NULL REFERENCES account(id));
-- who a face is not, as the person who added the picture said: not this person, or, without one, nobody of the family. box: as in item_person
CREATE TABLE not_them(id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES item(id), box TEXT NOT NULL, person_id TEXT REFERENCES person(id), said_by TEXT NOT NULL CHECK(length(said_by) > 0));
CREATE INDEX e1 ON added(account_id); CREATE INDEX e2 ON not_them(item_id);
