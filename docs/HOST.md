# Where your site can live

Your finished site is a folder of plain files. It needs no server program and no database, so it opens from your own computer, from a USB stick, or from any web host that can hold its files.

## The copy for a web host

At home, the pages point to your pictures where they lie in the archive. A web host needs the files themselves. One command writes them all into a new folder, and your AI can run it for you:

`python3 mementa.py host "~/Family site" --by "Rosa"`

The copy holds everything your family sees at home: every name, also of the living and the children, exact places on the map, and what cameras write into photos and films, such as the time and the location. It has the names of your files, but not the folders they lie in, which can name the person who added them. So ask the relatives who are in it, and put it only behind a lock. The command sends nothing.

**Made a copy with a Mementa that you loaded before January 2, 2027?** Load the new one, make the copy again, and put it up in place of the old one. The older copy can show "group 3" on a photo, for faces without a name, to everybody who opens it. The same is true for such a copy on a stick.

The copy is for looking. New photos, names, and interviews are added at home. Then you run the command again and upload the folder again.

## A copy for one side of the family

`python3 mementa.py host "~/Site for Kate" --for "Kate Lowell" --by "Rosa"`

This copy holds only what is on Kate's side. The pictures, names, and facts of the other side are not in the folder at all. Read [Who is looking](LOOKING.md) first: it says what still gets through.

## Way 1: Keep it at home

Do nothing, and the site stays on your computer. For a relative, put the copy on a USB stick or a disk. On their computer they open the file `index.html` in the folder. It works without the internet, and no company has it. Whoever holds the stick can read it.

## Way 2: A web host with a password on the folder

This is the way for home movies, because films are large. You rent space from a company that hosts websites. Before you pay, ask two things: can I put a password on a folder, and how large may one file be? Many hosts use a control panel called cPanel, where the lock is called [Directory Privacy](https://docs.cpanel.net/cpanel/files/directory-privacy/).

1. In the host's file manager, make an empty folder for the site.
2. Open Directory Privacy, choose that folder, and select “Password protect this directory.”
3. Add a user with a long password. The family can share it.
4. Put one small test page into the folder, and try the lock as described below.
5. When the lock holds, upload everything that is inside the copy.

Use only an address that begins with `https`. Without the s, the password travels in the open. When you upload again later, leave the file `.htaccess` on the host alone, because the lock is in it.

## Way 3: Cloudflare Pages, with a code by email

Each relative types their email address and gets a code. There is no password to share. Cloudflare has a free plan for this lock, meant for fewer than 50 people; it still asks for payment details. No file may be larger than 25 MiB, so most home movies do not fit.

1. Make a Cloudflare account. Under Workers & Pages, make a project by [dragging in a folder](https://developers.cloudflare.com/pages/get-started/direct-upload/#drag-and-drop) that holds only one small test page.
2. Lock both kinds of address, the main one and the one that each upload gets. The setting “Enable access policy” locks only the second kind. Cloudflare describes [all the steps for both](https://developers.cloudflare.com/pages/platform/known-issues/#enable-access-on-your-pagesdev-domain).
3. In the policy, allow only the email addresses of your relatives, and turn on [the code by email](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/one-time-pin/).
4. Try the lock on both addresses, as described below.
5. When both hold, upload the copy. Dragging takes up to 1,000 files. With Cloudflare's own command-line tool your AI can upload up to 20,000.

## Try the lock

Do this with the test page, and again after every upload.

1. Open a private window in your browser and go to the address. It must ask for a password or a code before it shows anything.
2. Do the same with `/data.js` at the end of the address. That file holds all the names and stories.
3. If either one opens without asking, take the files off the host first, and repair the lock after that.

## What a lock does not do

The company that runs the host has your files, and a relative who can open the site can also save a picture. An address that nobody knows is not a lock.

A site for everybody is something else. There, each picture and story needs its own yes, and a different command, `public copy`, makes a copy with only those.

We took the steps for both hosts from their own guides on Dec. 27, 2026. We have not yet run them with a real family's site.
