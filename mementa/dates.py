"""Dates as families know them: 1987, July 1987, about 1931, between 1901 and 1905."""
import datetime, re

THIS_YEAR = datetime.date.today().year
M = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
WORD = 'January February March April May June July August September October November December'.split()


def tidy(d):
    """a GEDCOM date -> 1987, 1987-07, 1987-07-14, 'about 1931', 'before 1950', 'after 1950', '1901 to 1905', or the words as they are"""
    d = re.sub(r'@#D\w+@ ', '', ' '.join((d or '').split()).upper())
    for a, w in enumerate(WORD):
        d = re.sub(rf'\b{w.upper()}\b', M[a], d)

    def one(m):
        day, mon, y = m[1], m[2], m[3]
        return y + (f'-{M.index(mon) + 1:02}' if mon else '') + (f'-{int(day):02}' if day else '')
    d = re.sub(rf'\b(?:(?:(\d\d?) )?({"|".join(M)}) )?(\d{{4}})\b', one, d)
    d = re.sub(r'^(?:ABT|ABOUT|CIRCA|CA|EST|CAL)\b\.? ?', 'about ', d)
    d = re.sub(r'^BEF(?:ORE)?\b\.? ?', 'before ', d)
    d = re.sub(r'^AFT(?:ER)?\b\.? ?', 'after ', d)
    d = re.sub(r'^(?:BET|FROM) (\S+) (?:AND|TO) (\S+)$', r'\1 to \2', d)
    return d


def year(d):
    m = re.search(r'(?<!\d)(\d{4})(?!\d)', d or '')
    return int(m[1]) if m else None
