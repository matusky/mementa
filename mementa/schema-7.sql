-- Since version 7: new photos and films wait until the person who added them has looked through them. An older archive gets these when it is opened, and nothing that is in it waits.
-- one file that waits for one person. While it waits it is 'held' too, so every page leaves it out. account_id: who added it; NULL: nobody signed in, so it waits for whoever is at the computer.
-- looked: which programs looked at it ("papers sexual"). marks: what they saw, a list of words, or "unread". choice: what the person said about this one file. done: 1 when the person was through and this one stays private
CREATE TABLE waits(id TEXT PRIMARY KEY, item_id TEXT NOT NULL REFERENCES item(id), account_id TEXT REFERENCES account(id), at INTEGER NOT NULL, looked TEXT NOT NULL DEFAULT '', marks TEXT NOT NULL DEFAULT '[]',
  choice TEXT CHECK(choice IN ('private','family')), done INTEGER NOT NULL DEFAULT 0);
-- somebody who was named for the first time on such a photo. They wait with it. id: the person
CREATE TABLE waits_person(id TEXT PRIMARY KEY REFERENCES person(id), account_id TEXT NOT NULL REFERENCES account(id));
CREATE UNIQUE INDEX f1 ON waits(item_id, coalesce(account_id, '')); CREATE INDEX f2 ON waits(account_id);
