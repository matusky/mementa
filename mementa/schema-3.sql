-- Since version 3: who is looking. An older archive gets these when it is opened.
-- man or woman, for the words "aunt" and "uncle". id: the person.
CREATE TABLE sex(id TEXT PRIMARY KEY REFERENCES person(id), value TEXT NOT NULL CHECK(value IN ('M','F')), said_by TEXT NOT NULL);
-- "a is the cousin of b", when nobody knows the people in between
CREATE TABLE told_kin(id TEXT PRIMARY KEY, person_id TEXT NOT NULL REFERENCES person(id), word TEXT NOT NULL, other_id TEXT NOT NULL REFERENCES person(id), said_by TEXT NOT NULL, CHECK(person_id <> other_id));
-- somebody who may look. address: what they sign in with. key: the secret in their own link. who: 'waits' for the keeper's yes, a 'person' of the tree, somebody who is 'not in the tree', or a 'guest'.
-- Only a person has eyes of their own; the others see the family as it is. says: the name of somebody who is not in the tree, or what they wrote about themselves.
CREATE TABLE visitor(id TEXT PRIMARY KEY, address TEXT UNIQUE, key TEXT NOT NULL UNIQUE, person_id TEXT REFERENCES person(id), says TEXT, yes_by TEXT,
  who TEXT NOT NULL DEFAULT 'waits' CHECK(who IN ('waits','person','not in the tree','guest')), CHECK((who='person') = (person_id IS NOT NULL)), CHECK((who='waits') = (yes_by IS NULL)));
-- what one person calls another: Dad, Grandpa Joe
CREATE TABLE calls(id TEXT PRIMARY KEY, looks_id TEXT NOT NULL REFERENCES person(id), person_id TEXT NOT NULL REFERENCES person(id), word TEXT NOT NULL, said_by TEXT NOT NULL, UNIQUE(looks_id, person_id));
CREATE INDEX b1 ON calls(looks_id);
