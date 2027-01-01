"""Dates as families know them: 1987, July 1987, about 1931, between 1901 and 1905."""
import datetime, re

THIS_YEAR = datetime.date.today().year
M = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()
WORD = 'January February March April May June July August September October November December'.split()


def tidy(d):
    """a date as a tree file or a person writes it -> 1987, 1987-07, 1987-07-14, 'about 1931', 'before 1950', 'after 1950', '1901 to 1905'. One that cannot be read stays as it was written"""
    said = re.sub(r'(?i)@#D\w+@ ', '', ' '.join((d or '').split()))
    d = ' '.join(said.upper().replace(',', ' ').split())
    d = re.sub(r'\b(\d\d?)(?:ST|ND|RD|TH)\b', r'\1', d)
    for a, w in zip(M, WORD):
        d = re.sub(rf'\b(?:{w.upper()}|{a}{"|SEPT" if a == "SEP" else ""})\b\.?', a, d)
    d = re.sub(rf'\b({"|".join(M)}) (\d\d?) (?=\d{{4}}\b)', r'\2 \1 ', d)      # March 4, 1931 -> 4 March 1931

    def one(m):
        day, mon, y = m[1], m[2], m[3]
        return y + (f'-{M.index(mon) + 1:02}' if mon else '') + (f'-{int(day):02}' if day else '')
    d = re.sub(rf'\b(?:(?:(\d\d?) )?({"|".join(M)}) )?(\d{{4}})\b', one, d)
    d = re.sub(r'^(?:ABT|ABOUT|CIRCA|CA|EST|CAL)\b\.? ?', 'about ', d)
    d = re.sub(r'^BEF(?:ORE)?\b\.? ?', 'before ', d)
    d = re.sub(r'^AFT(?:ER)?\b\.? ?', 'after ', d)
    d = re.sub(r'^(?:BET|FROM) (\S+) (?:AND|TO) (\S+)$', r'\1 to \2', d)
    return d if read(d) else said


def read(d):
    """is it a date in the form of the archive, with days that exist?"""
    day = r'\d{4}(?:-\d\d(?:-\d\d)?)?'
    if not re.fullmatch(rf'(?:about |before |after )?{day}|{day} to {day}', d):
        return False
    try:
        return all(datetime.date.fromisoformat(x) for x in re.findall(r'\d{4}-\d\d-\d\d', d))
    except ValueError:
        return False


def say(d):
    """1987-07-14 -> 14 July 1987, as the pages write it"""
    return re.sub(r'(?<!\d)(\d{4})-(\d\d)(?:-(\d\d))?(?!\d)', lambda m: ' '.join(filter(None, (m[3] and str(int(m[3])), WORD[int(m[2]) - 1], m[1]))) if 0 < int(m[2]) < 13 else m[0], d or '')


def year(d):
    m = re.search(r'(?<!\d)(\d{4})(?!\d)', d or '')
    return int(m[1]) if m else None
