# Who is looking

A family has one tree, and everybody in it stands somewhere else. Mementa keeps one archive, and shows it to each person from where they stand:

- **Your closest people come first.** You, your partner, your children, your grandchildren, your parents, your sisters and brothers, your grandparents, nieces and nephews, aunts and uncles, cousins, and then the rest of your side. One list decides this order and who is on your side: `NEAREST` in `mementa/looking.py`.
- **They have the names you use.** The same man is Joe, Dad, and Grandpa Joe.
- **Pictures, stories, and places follow.** Each one says why it is there: "Your mother is in it."
- **The other side is out of sight.** One press on Everyone shows it.
- **So are its days.** A year or a day that holds only the other side is not on the page Years, and no count speaks of it.

See it with a made-up family: `python3 mementa.py demo two-sides`

## Which one are you?

At home you can look through anybody's eyes: press the name at the top. On a web host, each relative comes with their own link. This is how a relative gets one:

**You know the address.** Start `python3 mementa.py serve` and press "Who may look". Write the email address, press who that is, and press Add. Mementa suggests somebody when the address holds their name. You can also choose "Not in the tree" or "A guest": they see the family as it is, with full names. The same page shows everybody on the list. There you change who somebody is, or take an address off.

The page opens only on the computer that holds the archive. The addresses stay in the archive. No page and no copy for a web host holds one. An address that you take off still stands in the list of changes, so that `undo` can bring it back.

This list says who somebody is. It does not open the site. The lock of your web host has a list of its own: put the address there too, or take it off there. Then make the copy again and upload it.

**They come first.**

1. They open the site and press "Which one are you?". They choose their face, or say how they are related. The page writes a short message for the person who keeps the archive. It sends nothing itself.
2. The keeper says yes, on the page "Who may look", or with this:

   `python3 mementa.py visitor kate@example.org --is "Kate Lowell" --by "Rosa"`

   It prints the end of their own link.
3. Make the copy for the web host again, upload it, and send them the link.

Until the keeper says yes, they see the family as it is, with full names.

`python3 mementa.py looks "Kate Lowell"` prints the family through Kate's eyes, and which names you should still ask her for.

## What nobody sees

Some things you may not want on the pages at all. Tell your AI "hold this photo back", and it writes `{"do": "hold", "id": "<id>"}` (`mementa.py write --help`). Photos that are hidden in iCloud come in like that. (New ones come first to the person who added them, with a mark: [NEW.md](NEW.md).) Nobody sees them then: not on your own pages, not in the search, and not in a new copy for a web host.

To see what is held back, start `python3 mementa.py serve` and press "Hidden photos", beside "Who may look". The page shows every photo, film, document, and recording that is held, by day, the newest first, and after them the people, facts, and stories. New photos that somebody kept private are there only for that person. "Show to everyone" opens one thing or a whole day to everybody who opens your site. "Undo" takes that back. For seven days you can also do that at the end of the page.

- **The page is only on the computer that holds the archive.** No copy for a web host has the page, a count, or a word of it.
- **It is not a lock.** Anybody who sits at this computer while `serve` runs can open the page, and the files lie in the folder of the archive as before.
- **It cannot call back what is out.** A copy that you made before you held a photo still has the photo. Make the copy again, upload it, and take the old one off.
- **It changes no words.** A story, a question, or a note that speaks of a held photo stays as it is. Hold the story too.
- **It is nobody or everybody.** Mementa cannot open a photo for some people only. A copy for one person (below) leaves out the other side of the family, by the tree and not by your choice for each photo.

## What do you call them?

Mementa makes "Aunt" and "Uncle" from the tree, also for those who married in. Cousins, sisters, brothers, and children have their first names. It does not guess what you call your parents and grandparents. Until somebody says it, it shows the full name.

A relative can type the word on the page, and their device remembers it. To keep it for good, write it into the archive:

```json
{"said_by": "Kate", "records": [
  {"do": "calls", "looks": "Kate Lowell", "person": "Joe Marsh", "word": "Grandpa Joe"},
  {"do": "sex", "person": "Joe Marsh", "value": "M"},
  {"do": "kin", "person": "Lin Example", "word": "cousin", "other": "Joe Marsh"}
]}
```

`sex` is needed for words such as aunt and uncle. A tree file usually brings it. `kin` is for "Lin is Joe's cousin" when nobody knows the people in between. Mementa does not invent them.

## What counts as your side

Your side is everybody you are related to, everybody who married one of them, and your partner's relatives. The parents of your son-in-law are not on it.

A marriage with an end, such as `1990 to 2003`, joins two sides only for the children of that marriage. If one of the two died in the last year, it counts as a marriage until death.

Pictures with nobody named are on no side. They stay visible, at the end.

A thing or a pet stands where its nearest owner stands ([Things and pets](THINGS.md)).

## When two people disagree

There is one tree for all. When two sources give different years, both stay, each with who said it. Pick one with `{"do": "pick", "fact": "<id>"}`. The page shows that one, with a small sign "Two versions". One press shows the other.

This also works when two people are named as somebody's father. The picked one carries the tree, and the other stays on the person's page.

## This is not a lock

"My family" only changes what the page shows. All the data is still in the folder, and anybody who can open the site can find it. A relative's own link says who they are. It does not prove it, and it can be passed on.

For a real separation there are two ways:

- **A copy for one person.** `mementa.py host <folder> --for "Kate Lowell" --by "Rosa"` leaves the other side out of the folder. Give each copy its own address and its own lock.
- **A door that knows who signed in,** and sends each person only their part. It is a server program, and Mementa has none. `only()` in `mementa/looking.py` gives the data that such a door may send.

Look at such a copy before you give it away. A picture with somebody of yours stays whole, also when others are in it; only their names are gone. The words of a story, a letter, a title, or a note are not changed, so they can still name anybody. So can the line that says who told it. And your side can be larger than you think: a grandchild of both families joins them, so that person sees both.
