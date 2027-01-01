"""The only way to write. Every write is part of a change, which keeps each row before and after, and can be undone.
The database refuses a write that comes another way."""
import contextlib, json, os, re, secrets, sqlite3, time

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = ('change', 'change_row')


# The same file can be here for two people, each with a record of their own (waits.py): the sum of the second one has a word behind it
SUM = 'substr(sha256, 1, 64)'
# what waits for somebody else, or is kept private by them. ?: the account that asks, or None for whoever is at the computer
SECRET = 'SELECT item_id FROM waits WHERE account_id IS NOT NULL AND account_id IS NOT ?'


def same(db, item):
    """the other records of the same file: [row]"""
    s = db.execute('SELECT sha256 FROM item WHERE id=?', (item,)).fetchone()
    return [r for r in db.execute("SELECT * FROM item WHERE sha256>=?1 AND sha256<?1||'!' ORDER BY rowid", (s[0][:64],)).fetchall() if r['id'] != item] if s else []


class Stop(Exception):
    """A step that cannot be done. The text says why, in plain words."""


def short(t, n=80):
    """one line of text that somebody typed on a page. A list or a number is no text"""
    if t is not None and not isinstance(t, str):
        raise Stop('This has to be text.')
    return re.sub(r'\s+', ' ', t or '').strip()[:n]


def read(path):
    """a connection that can only read"""
    db = sqlite3.connect('file:' + path.replace('%', '%25').replace('?', '%3f').replace('#', '%23') + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    return db


class Store:
    def __init__(self, path):
        new = not os.path.exists(path)
        self.folder = os.path.dirname(os.path.abspath(path))
        self.db = sqlite3.connect(path, isolation_level=None, timeout=20)
        os.chmod(path, 0o600)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA trusted_schema=ON')
        self.now = None
        self.adds = None      # who adds what the importer finds now: a function, path -> the account or None. Then new photos and films wait (waits.py)
        self.sent = {}      # the files that came in just now, through the page or with a folder: {path: account or None}
        self.db.create_function('in_a_change', 0, lambda: 1 if self.now else 0)
        if new:
            self._more('schema.sql', 1)
        if self.one('PRAGMA user_version')[0] < 2:
            self._more('schema-2.sql', 2)
        if self.one('PRAGMA user_version')[0] < 3:
            self._more('schema-3.sql', 3)
        if self.one('PRAGMA user_version')[0] < 4:
            self._more('schema-4.sql', 4)
        if self.one('PRAGMA user_version')[0] < 5:
            self._more('schema-5.sql', 5)
        if self.one('PRAGMA user_version')[0] < 6:
            self._more('schema-6.sql', 6)
        if self.one('PRAGMA user_version')[0] < 7:
            self._more('schema-7.sql', 7)
        self.cols = {t: [r['name'] for r in self.db.execute(f'PRAGMA table_info({t})')] for t in self._tables()}

    def _more(self, file, version):
        """new tables, each with its guard"""
        there = set(self._tables())
        with open(f'{HERE}/{file}', encoding='utf-8') as f:
            sql = f.read()
        guards = ''.join(f"CREATE TRIGGER guard_{t}_{op.lower()} BEFORE {op} ON {t} WHEN in_a_change() IS NOT 1 BEGIN SELECT RAISE(ABORT, 'write through mementa/store.py'); END;"
                         for t in re.findall(r'CREATE TABLE (\w+)', sql) if t not in there for op in ('INSERT', 'UPDATE', 'DELETE'))
        self.db.executescript(f'BEGIN;{sql}{guards}PRAGMA user_version={version};COMMIT;')

    def _tables(self):
        return [r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'") if r[0] not in LOG]

    def all(self, sql, *a):
        return self.db.execute(sql, a).fetchall()

    def one(self, sql, *a):
        return self.db.execute(sql, a).fetchone()

    @contextlib.contextmanager
    def change(self, why, undoes=None):
        """All or nothing. A change that touches no row leaves no trace."""
        if self.now:
            raise RuntimeError('one change at a time')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            self.now = Change(self)
            self.now.id = self.db.execute('INSERT INTO change(at, why, undoes) VALUES(?,?,?)', (int(time.time()), why, undoes)).lastrowid
            yield self.now
            self.db.execute('COMMIT' if self.now.seq else 'ROLLBACK')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        finally:
            self.now = None

    def undo(self, number):
        """Put every row back as it was before that change. Refused when a later change touched one of them."""
        with self.change(f'undo change {number}') as ch:
            ch.reverse(number)


class Change:
    def __init__(self, store):
        self.store, self.db, self.id, self.seq = store, store.db, 0, 0

    def reverse(self, number, keep=None):
        """Look up and undo under the same write lock. A pet that has since been named by hand can stay."""
        c = self.store.one('SELECT * FROM change WHERE id=?', number)
        if c and c['undone_by'] == number:
            raise Stop('What this change was about was thrown away for good. It cannot come back.')
        if not c or c['undone_by'] or number == self.id:
            raise Stop('That change is not there, or it is undone already.')
        for r in self.store.all('SELECT * FROM change_row WHERE change_id=? ORDER BY seq DESC', number):
            before, after = (json.loads(r[k]) if r[k] else None for k in ('before', 'after'))
            if keep and keep(r['tbl'], r['row_id'], before, after):
                continue
            if self.row(r['tbl'], r['row_id']) != after:
                raise Stop('A later change touched one of these records. Undo that one first.')
            try:
                self.put(r['tbl'], r['row_id'], before, after)
            except sqlite3.IntegrityError:
                raise Stop('Something that came later hangs on one of these records. Undo that one first.')
        self.db.execute('UPDATE change SET undoes=? WHERE id=?', (number, self.id))
        self.db.execute('UPDATE change SET undone_by=? WHERE id=?', (self.id, number))

    def row(self, tbl, row_id):
        r = self.db.execute(f'SELECT * FROM {tbl} WHERE id=?', (row_id,)).fetchone()
        return dict(r) if r else None

    def put(self, tbl, row_id, after, before):
        if after is None:
            self.db.execute(f'DELETE FROM {tbl} WHERE id=?', (row_id,))
        elif before is None:
            self.db.execute(f'INSERT INTO {tbl}({",".join(after)}) VALUES({",".join("?" * len(after))})', list(after.values()))
            after = self.row(tbl, row_id)      # with the defaults
        else:
            k = [c for c in after if after[c] != before[c]]
            self.db.execute(f'UPDATE {tbl} SET {",".join(c + "=?" for c in k)} WHERE id=?', [after[c] for c in k] + [row_id])
        self.seq += 1
        text = lambda o: json.dumps(o, ensure_ascii=False) if o else None
        self.db.execute('INSERT INTO change_row VALUES(?,?,?,?,?,?)', (self.id, self.seq, tbl, row_id, text(before), text(after)))

    def add(self, tbl, /, **row):
        row = {'id': secrets.token_hex(5), **row}
        self._known(tbl, row)
        self.put(tbl, row['id'], row, None)
        return row['id']

    def set(self, tbl, row_id, /, **fields):
        """True when something was different."""
        self._known(tbl, fields)
        before = self.row(tbl, row_id)
        if before is None:
            raise Stop(f'There is no {tbl} with the id {row_id}.')
        if all(before[k] == v for k, v in fields.items()):
            return False
        self.put(tbl, row_id, {**before, **fields}, before)
        return True

    def burn(self, gone, clean):
        """Out of the history too, not only out of the tables. gone(tbl, row) -> this row goes; clean(tbl, id, row) -> the row as it may stay. Nothing of this comes back with an undo."""
        for r in self.store.all('SELECT * FROM change_row'):
            l = [json.loads(r[k]) if r[k] else None for k in ('before', 'after')]
            if any(x and gone(r['tbl'], x) for x in l):
                self.db.execute('DELETE FROM change_row WHERE change_id=? AND seq=?', (r['change_id'], r['seq']))
                self.seq += 1      # also when nothing else was done: this has to be kept
                continue
            new = [x and clean(r['tbl'], r['row_id'], x) for x in l]
            if new != l:
                self.db.execute('UPDATE change_row SET before=?, after=? WHERE change_id=? AND seq=?', (*(json.dumps(x, ensure_ascii=False) if x else None for x in new), r['change_id'], r['seq']))
                self.seq += 1
        self.db.execute('UPDATE change SET undone_by=id WHERE undone_by IS NULL AND (id=? OR id NOT IN (SELECT change_id FROM change_row))', (self.id,))

    def take_out(self, tbl, row_id):
        self.put(tbl, row_id, None, self.row(tbl, row_id))

    def _known(self, tbl, fields):
        bad = set(fields) - set(self.store.cols[tbl])
        if bad:
            raise Stop(f'{tbl} has no field {", ".join(sorted(bad))}. It has: {", ".join(self.store.cols[tbl])}.')

    # an import finds its own rows again by the key of its source
    def known(self, system, key):
        r = self.db.execute('SELECT row_id FROM ref WHERE system=? AND key=?', (system, key)).fetchone()
        return r[0] if r else None

    def remember(self, system, key, tbl, row_id):
        self.add('ref', system=system, key=key, tbl=tbl, row_id=row_id)
        return row_id
